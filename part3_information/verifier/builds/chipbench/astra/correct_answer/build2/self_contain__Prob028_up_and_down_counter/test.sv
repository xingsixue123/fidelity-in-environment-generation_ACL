`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg mode = 0;
  wire [3:0] number_ref, number_dut;
  wire zero_ref, zero_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h1a738b2f;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (number_dut !== number_ref)) begin
          bad=1;
          if(errors<8) $display("number at %0t: expected %h, got %h", $time, number_ref, number_dut);
        end
        if ((1) && (zero_dut !== zero_ref)) begin
          bad=1;
          if(errors<8) $display("zero at %0t: expected %h, got %h", $time, zero_ref, zero_dut);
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

    mode=0;repeat(35)tick();mode=1;repeat(35)tick();
    for(i=0;i<700;i=i+1)begin mode=rng(0);tick();if(i%97==0)begin if(i[0])reset_dut();else short_reset();end end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
