`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg [7:0] a = 0;
  reg [7:0] b = 0;
  reg [7:0] c = 0;
  wire [7:0] d_ref, d_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h8ff34781;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (d_dut !== d_ref)) begin
          bad=1;
          if(errors<8) $display("d at %0t: expected %h, got %h", $time, d_ref, d_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk=1; #1; check();
      #4; clk=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst_n=1; #1; rst_n=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst_n=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst_n=0; #1; check();
      #1; rst_n=1; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    for(i=0;i<256;i=i+1)begin a=i;b=255-i;c=128;tick();a=255;b=i;c=255;tick();a=255;b=255;c=i;tick();a=i;b=i;c=i;tick();end
    for(i=0;i<1000;i=i+1)begin a=rng(0);b=rng(0);c=rng(0);tick();if(i%103==0)begin if(i[0])reset_dut();else short_reset();end end
    repeat(3)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
