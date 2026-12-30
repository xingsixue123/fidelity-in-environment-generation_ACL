`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg data = 0;
  wire match_ref, match_dut;
  wire not_match_ref, not_match_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h1fe68f02;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (match_dut !== match_ref)) begin
          bad=1;
          if(errors<8) $display("match at %0t: expected %h, got %h", $time, match_ref, match_dut);
        end
        if ((1) && (not_match_dut !== not_match_ref)) begin
          bad=1;
          if(errors<8) $display("not_match at %0t: expected %h, got %h", $time, not_match_ref, not_match_dut);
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
task send6(input [5:0] bits_in);integer b;begin for(b=5;b>=0;b=b-1)begin data=bits_in[b];tick();end end endtask
  initial begin
    reset_dut();

    for(i=0;i<64;i=i+1) begin send6(i);send6(6'b011100);end
    for(i=0;i<100;i=i+1)begin send6(rng(0));end
    for(i=0;i<6;i=i+1)begin repeat(i)begin data=rng(0);tick();end reset_dut();send6(6'b011100);end
    tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
