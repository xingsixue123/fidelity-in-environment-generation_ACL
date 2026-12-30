`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk,
  input wenc,
  input [$clog2(DEPTH)-1:0] waddr,
  input [WIDTH-1:0] wdata,
  input rclk,
  input renc,
  input [$clog2(DEPTH)-1:0] raddr,
  output reg [WIDTH-1:0] rdata
);
  reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
  always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,winc,rinc; reg [7:0] wdata;
  wire wfull_r,rempty_r,wfull_d,rempty_d; wire [7:0] rdata_r,rdata_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),
    .wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),
    .wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
  task check; begin #1; samples=samples+1;
    if({wfull_r,rempty_r,rdata_r}!=={wfull_d,rempty_d,rdata_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%b%b%h dut=%b%b%h",$time,wfull_r,rempty_r,rdata_r,wfull_d,rempty_d,rdata_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; winc=0; rinc=0; wdata=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(k=0;k<18;k=k+1) begin @(negedge clk); winc=1; wdata=8'h30+k; end
    @(negedge clk); winc=0;
    for(k=0;k<18;k=k+1) begin @(negedge clk); rinc=1; end
    @(negedge clk); rinc=0;
    for(k=0;k<10000;k=k+1) begin
      @(negedge clk); winc=$urandom; rinc=$urandom; wdata=$urandom;
    end
    @(negedge clk); rst_n=0; winc=1; rinc=1; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
