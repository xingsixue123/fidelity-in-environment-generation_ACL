`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg valid_in = 0;
  reg [23:0] data_in = 0;
  wire valid_out_ref, valid_out_dut;
  wire [127:0] data_out_ref, data_out_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h36fbef9f;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (valid_out_dut !== valid_out_ref)) begin
          bad=1;
          if(errors<8) $display("valid_out at %0t: expected %h, got %h", $time, valid_out_ref, valid_out_dut);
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

    valid_in=1;
    for(i=0;i<256;i=i+1)begin data_in=(i*32'h010307)^32'h93a56c;tick();end
    for(i=0;i<1800;i=i+1)begin valid_in=(rng(0)%4!=0);data_in=rng(0);tick();if(i%113==0)begin if(i[0])reset_dut();else short_reset();end end
    for(i=0;i<18;i=i+1)begin reset_dut();valid_in=1;repeat(i)begin data_in=rng(0);tick();end valid_in=0;repeat(5)tick();end
    valid_in=0;repeat(8)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
