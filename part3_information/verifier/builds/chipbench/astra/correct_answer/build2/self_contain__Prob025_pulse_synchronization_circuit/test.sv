`timescale 1ns/1ps
module tb;
  reg clk_fast = 0;
  reg clk_slow = 0;
  reg rst_n = 0;
  reg data_in = 0;
  wire data_out_ref, data_out_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h3fcd1e04;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
  TopModule dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (data_out_dut !== data_out_ref)) begin
          bad=1;
          if(errors<8) $display("data_out at %0t: expected %h, got %h", $time, data_out_ref, data_out_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk_fast=1; #1; check();
      #4; clk_fast=0; #1; check();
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

always #50 clk_slow=~clk_slow;
always @(posedge clk_slow or negedge clk_slow)begin #0.1;check();end
  initial begin
    reset_dut();

    data_in=0;repeat(40)tick();
    for(i=0;i<40;i=i+1)begin
      repeat(i%10)tick();data_in=1;tick();data_in=0;repeat(45)tick();
    end
    // Consecutive high fast-clock samples are distinct toggles, not one edge.
    for(i=2;i<5;i=i+1)begin data_in=1;repeat(i)tick();data_in=0;repeat(60)tick();end
    for(i=0;i<12;i=i+1)begin data_in=1;tick();data_in=0;repeat(i)tick();reset_dut();repeat(40)tick();end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
