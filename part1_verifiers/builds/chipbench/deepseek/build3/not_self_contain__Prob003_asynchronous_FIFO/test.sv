`timescale 1ns/1ps
module tb;
    reg wclk=0, rclk=0;
    always #7 wclk=~wclk;
    always #11 rclk=~rclk;
    reg wrstn,rrstn,winc,rinc; reg [7:0] wdata; wire wf1,wf2,re1,re2; wire [7:0] rd1,rd2; integer errors=0,samples=0,i;
    RefModule r(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf1),.rempty(re1),.rdata(rd1));
    TopModule d(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf2),.rempty(re2),.rdata(rd2));
    always @(posedge wclk or posedge rclk) begin #1; samples=samples+1; if({wf1,re1,rd1}!=={wf2,re2,rd2}) begin errors=errors+1; if(errors<8) $display("bad t=%0t ref=%b%b%h dut=%b%b%h",$time,wf1,re1,rd1,wf2,re2,rd2); end end
    always @(negedge wrstn or negedge rrstn) begin #1; samples=samples+1; if({wf1,re1,rd1}!=={wf2,re2,rd2}) errors=errors+1; end
    initial begin
        wrstn=0; rrstn=0; winc=0; rinc=0; wdata=0;
        #13 wrstn=1;
        #9 rrstn=1;
        fork
            begin
                for(i=0;i<40;i=i+1) begin @(negedge wclk); winc=(i%7!=3); wdata=8'h80+i; end
                @(negedge wclk); winc=0;
                repeat(100) @(negedge wclk);
                for(i=0;i<18;i=i+1) begin @(negedge wclk); winc=1; wdata=8'hc0+i; end
                @(negedge wclk); winc=0;
                repeat(50) @(negedge wclk);
            end
            begin
                repeat(8) @(negedge rclk);
                for(i=0;i<50;i=i+1) begin @(negedge rclk); rinc=(i%5!=2); end
                @(negedge rclk); rinc=0;
                repeat(80) @(negedge rclk);
                for(i=0;i<20;i=i+1) begin @(negedge rclk); rinc=1; end
                @(negedge rclk); rinc=0;
            end
        join
        repeat(10) @(negedge rclk); $finish;
    end
    initial begin #120000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end
always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end
endmodule
