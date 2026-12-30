`timescale 1ns/1ps
module tb;
reg completed=0;
reg wclk;
reg rclk;
reg wrstn;
reg rrstn;
reg winc;
reg rinc;
reg [7:0] wdata;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;
RefModule oracle(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
wire [9:0] expected = {wfull_ref, rempty_ref, rdata_ref};
wire [9:0] actual = {wfull_dut, rempty_dut, rdata_dut};
wire f1_ref,e1_ref,f1_dut,e1_dut;wire [4:0] d1_ref,d1_dut;
RefModule #(.WIDTH(5),.DEPTH(4)) size1_ref(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]),.wfull(f1_ref),.rempty(e1_ref),.rdata(d1_ref));
TopModule #(.WIDTH(5),.DEPTH(4)) size1_dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]),.wfull(f1_dut),.rempty(e1_dut),.rdata(d1_dut));
wire f2_ref,e2_ref,f2_dut,e2_dut;wire [11:0] d2_ref,d2_dut;
RefModule #(.WIDTH(12),.DEPTH(32)) size2_ref(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata({wdata[3:0],wdata}),.wfull(f2_ref),.rempty(e2_ref),.rdata(d2_ref));
TopModule #(.WIDTH(12),.DEPTH(32)) size2_dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata({wdata[3:0],wdata}),.wfull(f2_dut),.rempty(e2_dut),.rdata(d2_dut));
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

if({f1_ref,e1_ref} !== {f1_dut,e1_dut})bad=1;
for(bitno=0;bitno<5;bitno=bitno+1)if(d1_ref[bitno] !== 1'bx && d1_ref[bitno] !== d1_dut[bitno])bad=1;
if({f2_ref,e2_ref} !== {f2_dut,e2_dut})bad=1;
for(bitno=0;bitno<12;bitno=bitno+1)if(d2_ref[bitno] !== 1'bx && d2_ref[bitno] !== d2_dut[bitno])bad=1;
        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step; begin #2; check(); end endtask
integer ticks=0;
task advance;begin #1;ticks=ticks+1;wclk=(ticks%6>=3);rclk=((ticks+2)%10>=5);#1;check();end endtask
initial begin
wclk='0; rclk='0; wrstn='0; rrstn='0; winc='0; rinc='0; wdata='0;
#1; checking=1;
wrstn=1;rrstn=1;#1;
wrstn=0;rrstn=0;#2;check();repeat(20)advance();wrstn=1;rrstn=1;
for(k=0;k<5;k=k+1)begin
winc=1;rinc=0;repeat(160)begin wdata=rnd();advance();end
winc=1;rinc=1;repeat(210)begin wdata=rnd();advance();end
winc=0;rinc=1;repeat(220)advance();end
for(i=0;i<5000;i=i+1)begin if(!wclk)begin winc=(rnd()%4!=0);wdata=rnd();end if(!rclk)rinc=(rnd()%3!=0);advance();end
winc=0;rinc=0;wrstn=0;rrstn=0;#1;check();repeat(20)advance();wrstn=1;repeat(15)advance();rrstn=1;
winc=1;repeat(160)begin wdata=rnd();advance();end winc=0;rinc=1;repeat(250)advance();
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

// Library RAM explicitly supplied by the task. It has no reset on storage or rdata.
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] mem[0:DEPTH-1];
always @(posedge wclk)if(wenc)mem[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=mem[raddr];
endmodule
