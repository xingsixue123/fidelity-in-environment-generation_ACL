`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg [7:0] data_in = 0;
  reg valid_a = 0;
  reg ready_b = 0;
  wire ready_a_ref, ready_a_dut;
  wire valid_b_ref, valid_b_dut;
  wire [9:0] data_out_ref, data_out_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h98c475e6;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (ready_a_dut !== ready_a_ref)) begin
          bad=1;
          if(errors<8) $display("ready_a at %0t: expected %h, got %h", $time, ready_a_ref, ready_a_dut);
        end
        if ((1) && (valid_b_dut !== valid_b_ref)) begin
          bad=1;
          if(errors<8) $display("valid_b at %0t: expected %h, got %h", $time, valid_b_ref, valid_b_dut);
        end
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

    valid_a=1;ready_b=1;data_in=255;repeat(24)tick();
    for(i=0;i<40;i=i+1)begin
      ready_b=0;valid_a=1;repeat(4)begin data_in=rng(0);tick();end
      repeat(9)begin data_in=rng(0);tick();end
      ready_b=1;valid_a=i%2;repeat(5)begin data_in=rng(0);tick();end
    end
    for(i=0;i<1500;i=i+1)begin data_in=rng(0);valid_a=rng(0)%4!=0;ready_b=rng(0)%3!=0;tick();if(i%157==0)begin if(i[0])reset_dut();else short_reset();end end
    valid_a=0;ready_b=1;repeat(8)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
