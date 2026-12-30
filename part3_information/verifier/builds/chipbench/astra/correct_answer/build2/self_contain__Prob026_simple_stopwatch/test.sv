`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  wire [5:0] second_ref, second_dut;
  wire [5:0] minute_ref, minute_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hde0497bd;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (second_dut !== second_ref)) begin
          bad=1;
          if(errors<8) $display("second at %0t: expected %h, got %h", $time, second_ref, second_dut);
        end
        if ((1) && (minute_dut !== minute_ref)) begin
          bad=1;
          if(errors<8) $display("minute at %0t: expected %h, got %h", $time, minute_ref, minute_dut);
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

    repeat(3900)tick(); reset_dut();repeat(62)tick();reset_dut();repeat(3700)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
