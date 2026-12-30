`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] mux_out_ref;
  wire [1:0] mux_out_dut;
  RefModule good(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule dut(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^mux_out_ref !== 1'bx) && (mux_out_ref !== mux_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch mux_out t=%0t ref=%h dut=%h",$time,mux_out_ref,mux_out_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    d0='0;
    d1='0;
    d2='0;
    d3='0;
    sel='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      d0=$urandom;
      d1=$urandom;
      d2=$urandom;
      d3=$urandom;
      sel=$urandom;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
