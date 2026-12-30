`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  reg rst = 0;
  wire clk_out7_ref, clk_out7_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h28b7bd67;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
  TopModule dut (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (clk_out7_dut !== clk_out7_ref)) begin
          bad=1;
          if(errors<8) $display("clk_out7 at %0t: expected %h, got %h", $time, clk_out7_ref, clk_out7_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk_in=1; #1; check();
      #4; clk_in=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst=1; #1; rst=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst=0; #1; check();
      #1; rst=1; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    repeat(140)tick();for(i=0;i<14;i=i+1)begin repeat(i+1)tick();reset_dut();end repeat(70)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
