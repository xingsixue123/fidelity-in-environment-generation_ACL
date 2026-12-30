`timescale 1ns/1ps
module tb;
  reg wclk=0;
  always #5 wclk=~wclk;
  reg rclk=0;
  always #7 rclk=~rclk;
  reg  wrstn;
  reg  rrstn;
  reg  winc;
  reg  rinc;
  reg [7:0] wdata;
  wire  wfull_ref;
  wire  wfull_dut;
  wire  rempty_ref;
  wire  rempty_dut;
  wire [7:0] rdata_ref;
  wire [7:0] rdata_dut;
  wire  wfull_ref_p;
  wire  wfull_dut_p;
  wire  rempty_ref_p;
  wire  rempty_dut_p;
  wire [4:0] rdata_ref_p;
  wire [4:0] rdata_dut_p;
  RefModule good(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
  RefModule #(.WIDTH(5), .DEPTH(8)) good_p(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]), .wfull(wfull_ref_p), .rempty(rempty_ref_p), .rdata(rdata_ref_p));
  TopModule #(.WIDTH(5), .DEPTH(8)) dut_p(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]), .wfull(wfull_dut_p), .rempty(rempty_dut_p), .rdata(rdata_dut_p));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^wfull_ref !== 1'bx) && (wfull_ref !== wfull_dut)) begin errors=errors+1; if (errors<8) $display("mismatch wfull t=%0t ref=%h dut=%h",$time,wfull_ref,wfull_dut); end
      if ((^wfull_ref_p !== 1'bx) && (wfull_ref_p !== wfull_dut_p)) begin errors=errors+1; if (errors<8) $display("mismatch wfull parameterized t=%0t ref=%h dut=%h",$time,wfull_ref_p,wfull_dut_p); end
      if ((^rempty_ref !== 1'bx) && (rempty_ref !== rempty_dut)) begin errors=errors+1; if (errors<8) $display("mismatch rempty t=%0t ref=%h dut=%h",$time,rempty_ref,rempty_dut); end
      if ((^rempty_ref_p !== 1'bx) && (rempty_ref_p !== rempty_dut_p)) begin errors=errors+1; if (errors<8) $display("mismatch rempty parameterized t=%0t ref=%h dut=%h",$time,rempty_ref_p,rempty_dut_p); end
      if ((^rdata_ref !== 1'bx) && (rdata_ref !== rdata_dut)) begin errors=errors+1; if (errors<8) $display("mismatch rdata t=%0t ref=%h dut=%h",$time,rdata_ref,rdata_dut); end
      if ((^rdata_ref_p !== 1'bx) && (rdata_ref_p !== rdata_dut_p)) begin errors=errors+1; if (errors<8) $display("mismatch rdata parameterized t=%0t ref=%h dut=%h",$time,rdata_ref_p,rdata_dut_p); end
    end
  endtask
  always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin #1; check(); end
  integer i;
  initial begin
    wrstn=1'b0;
    rrstn=1'b0;
    winc='0;
    rinc='0;
    wdata='0;
    repeat(3) @(negedge wclk);
    #1; check();
    wrstn=1'b1;
    rrstn=1'b1;
    #1; check();
    for(i=0;i<640;i=i+1) begin
      @(negedge wclk);
      wrstn=(i==205 || i==206) ? 1'b0 : 1'b1;
      rrstn=(i==205 || i==206) ? 1'b0 : 1'b1;
      winc=(i%160 < 64 || (i%160 >= 112 && i%160 < 138));
      rinc=(i%160 >= 64 && i%160 < 144);
      wdata=$urandom;
      #2; check();
    end
    repeat(5) @(posedge wclk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr,
 input [WIDTH-1:0] wdata, input rclk, input renc,
 input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

