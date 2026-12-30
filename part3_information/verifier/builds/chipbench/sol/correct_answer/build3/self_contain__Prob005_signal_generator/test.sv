`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg [1:0] wave_choice;
  wire [4:0] wave_ref;
  wire [4:0] wave_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^wave_ref !== 1'bx) && (wave_ref !== wave_dut)) begin errors=errors+1; if (errors<8) $display("mismatch wave t=%0t ref=%h dut=%h",$time,wave_ref,wave_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    wave_choice='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      wave_choice=(i/37)%3;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
