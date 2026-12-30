`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,read_en,write_en; reg [7:0] read_addr,write_addr; reg [3:0] write_data;
  wire [3:0] read_r,read_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_d));
  task check; begin #1; samples=samples+1;
    if(read_r!==read_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t ref=%h dut=%h",$time,read_r,read_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<8;k=k+1) begin
      @(negedge clk); write_en=1; write_addr=k; write_data=4'hA+k; read_en=0;
    end
    @(negedge clk); write_en=0; read_en=1;
    for(k=0;k<8;k=k+1) begin @(negedge clk); read_addr=k; end
    for(k=0;k<5000;k=k+1) begin
      @(negedge clk); read_en=$urandom; write_en=$urandom;
      read_addr=$urandom; write_addr=$urandom; write_data=$urandom;
    end
    @(negedge clk); rst_n=0; read_en=0; write_en=0; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; read_en=0; read_addr=8'd0;
    repeat(10) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
