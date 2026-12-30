`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  read_en;
  reg  write_en;
  reg [7:0] read_addr;
  reg [7:0] write_addr;
  reg [3:0] write_data;
  wire [3:0] read_data_ref;
  wire [3:0] read_data_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^read_data_ref !== 1'bx) && (read_data_ref !== read_data_dut)) begin errors=errors+1; if (errors<8) $display("mismatch read_data t=%0t ref=%h dut=%h",$time,read_data_ref,read_data_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    read_en='0;
    write_en='0;
    read_addr='0;
    write_addr='0;
    write_data='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<480;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      read_en=((i%11) != 0);
      write_en=((i%7) < 4);
      read_addr=(i*3)%8;
      write_addr=(i*5)%8;
      write_data=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
