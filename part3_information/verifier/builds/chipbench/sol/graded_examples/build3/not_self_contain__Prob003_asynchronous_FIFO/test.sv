`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  wclk;
  reg  rclk;
  reg  wrstn;
  reg  rrstn;
  reg  winc;
  reg  rinc;
  reg [7:0] wdata;
  wire  ref_wfull, dut_wfull;
  wire  ref_rempty, dut_rempty;
  wire [7:0] ref_rdata, dut_rdata;
  RefModule ref_inst (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(ref_wfull), .rempty(ref_rempty), .rdata(ref_rdata));
  TopModule dut_inst (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(dut_wfull), .rempty(dut_rempty), .rdata(dut_rdata));
  initial begin wclk=0; forever #5 wclk=~wclk; end
  initial begin rclk=0; forever #7 rclk=~rclk; end
  wire s_ref_wfull,s_ref_rempty,s_dut_wfull,s_dut_rempty;
  wire [4:0] s_ref_rdata,s_dut_rdata;
  RefModule #(.WIDTH(5),.DEPTH(8)) s_ref_inst (.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(s_ref_wfull),.rempty(s_ref_rempty),.rdata(s_ref_rdata));
  TopModule #(.WIDTH(5),.DEPTH(8)) s_dut_inst (.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(s_dut_wfull),.rempty(s_dut_rempty),.rdata(s_dut_rdata));
  task check;
    begin
      samples=samples+1;
      if ({ref_wfull,ref_rempty,s_ref_wfull,s_ref_rempty} !== {dut_wfull,dut_rempty,s_dut_wfull,s_dut_rempty} || ((^ref_rdata !== 1'bx) && (ref_rdata !== dut_rdata)) || ((^s_ref_rdata !== 1'bx) && (s_ref_rdata !== s_dut_rdata))) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial wrstn=0;
  initial rrstn=0;
  initial winc=0;
  initial rinc=0;
  initial wdata=0;
  initial begin
    #2;
    repeat (3) @(negedge wclk);
    #1; check;
    wrstn=1;
    rrstn=1;
    #1; check;
    rinc=0; winc=1;
    repeat (24) begin @(negedge wclk); wdata=wdata+1'b1; @(posedge wclk); #2; check; end
    @(negedge wclk); winc=0;
    repeat (4) begin @(posedge rclk); #2; check; end
    rinc=1;
    repeat (24) begin @(posedge rclk); #2; check; end
    @(negedge wclk); rinc=0;
    repeat (800) begin
      @(negedge wclk);
      winc=($urandom%4==0);
      rinc=($urandom%4==0);
      wdata=$urandom;
      #1; check;
      @(posedge wclk); #2; check;
    end
    @(negedge wclk); winc=0; rinc=0; wrstn=0; rrstn=0; #1; check;
    repeat (2) begin @(posedge wclk); #2; check; end
    @(negedge wclk); wrstn=1; rrstn=1; #1; check;
    repeat (24) begin @(posedge wclk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if(renc) rdata <= RAM_MEM[raddr];
endmodule
