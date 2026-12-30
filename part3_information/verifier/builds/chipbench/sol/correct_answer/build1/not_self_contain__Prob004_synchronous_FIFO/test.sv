`timescale 1ns/1ps
module tb;
  localparam WIDTH=8;
  reg  clk;
  reg  rst_n;
  reg  winc;
  reg  rinc;
  reg [WIDTH-1:0] wdata;
  wire  ref_wfull, dut_wfull;
  wire  ref_rempty, dut_rempty;
  wire [WIDTH-1:0] ref_rdata, dut_rdata;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(ref_wfull), .rempty(ref_rempty), .rdata(ref_rdata));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(dut_wfull), .rempty(dut_rempty), .rdata(dut_rdata));
  wire ref_wfull_p,dut_wfull_p,ref_rempty_p,dut_rempty_p;
  wire [4:0] ref_rdata_p,dut_rdata_p;
  RefModule #(.WIDTH(5),.DEPTH(8)) ref_p (.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(ref_wfull_p),.rempty(ref_rempty_p),.rdata(ref_rdata_p));
  TopModule #(.WIDTH(5),.DEPTH(8)) dut_p (.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(dut_wfull_p),.rempty(dut_rempty_p),.rdata(dut_rdata_p));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_wfull !== dut_wfull) || (ref_rempty !== dut_rempty) || (ref_rdata !== dut_rdata) || (ref_wfull_p !== dut_wfull_p) || (ref_rempty_p !== dut_rempty_p) || (ref_rdata_p !== dut_rdata_p)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial winc=0;
  initial rinc=0;
  initial wdata=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      winc=(i<160)?((i%80)<40):($urandom%4!=0);
      rinc=(i<160)?((i%80)>=40):($urandom%4!=0);
      wdata=$urandom;
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule

