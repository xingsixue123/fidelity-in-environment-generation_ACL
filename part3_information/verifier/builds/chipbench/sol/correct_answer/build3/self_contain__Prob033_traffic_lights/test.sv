`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  pass_request;
  wire [7:0] clock_ref;
  wire [7:0] clock_dut;
  wire  red_ref;
  wire  red_dut;
  wire  yellow_ref;
  wire  yellow_dut;
  wire  green_ref;
  wire  green_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^clock_ref !== 1'bx) && (clock_ref !== clock_dut)) begin errors=errors+1; if (errors<8) $display("mismatch clock t=%0t ref=%h dut=%h",$time,clock_ref,clock_dut); end
      if ((^red_ref !== 1'bx) && (red_ref !== red_dut)) begin errors=errors+1; if (errors<8) $display("mismatch red t=%0t ref=%h dut=%h",$time,red_ref,red_dut); end
      if ((^yellow_ref !== 1'bx) && (yellow_ref !== yellow_dut)) begin errors=errors+1; if (errors<8) $display("mismatch yellow t=%0t ref=%h dut=%h",$time,yellow_ref,yellow_dut); end
      if ((^green_ref !== 1'bx) && (green_ref !== green_dut)) begin errors=errors+1; if (errors<8) $display("mismatch green t=%0t ref=%h dut=%h",$time,green_ref,green_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    pass_request='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<470;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      pass_request=((i%120)>=70 && (i%120)<77);
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
