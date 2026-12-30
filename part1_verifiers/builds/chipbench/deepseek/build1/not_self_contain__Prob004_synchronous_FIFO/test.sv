`timescale 1ns/1ps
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

module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,winc,rinc; reg [7:0] wdata;
    wire wfull_r,rempty_r,wfull_d,rempty_d; wire [7:0] rdata_r,rdata_d;
    wire [17:0] all_r={wfull_r,rempty_r,rdata_r}, all_d={wfull_d,rempty_d,rdata_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
    integer errors=0,samples=0,i,j; reg check_on=0; reg seen_read=0;
    task check; begin if(check_on) begin samples=samples+1;
        if({wfull_r,rempty_r}!=={wfull_d,rempty_d}) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t flags ref=%b dut=%b",$time,{wfull_r,rempty_r},{wfull_d,rempty_d}); end
        if(seen_read && (rdata_r!==rdata_d)) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rdata ref=%h dut=%h",$time,rdata_r,rdata_d); end
    end end endtask
    always @(posedge clk) begin #1; check; end
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) seen_read <= 1'b0;
        else if(check_on && rinc && !rempty_r) seen_read <= 1'b1;
    end
    initial begin
        rst_n=0;winc=0;rinc=0;wdata=0;
        repeat(5) @(negedge clk); @(negedge clk); rst_n=1;
        repeat(5) @(negedge clk); check_on=1;
        // fill more than depth
        for(i=0;i<24;i=i+1) begin @(negedge clk); winc=1; rinc=0; wdata=i; end
        @(negedge clk); winc=0;
        repeat(3) @(negedge clk);
        // drain
        for(i=0;i<24;i=i+1) begin @(negedge clk); rinc=1; winc=0; end
        @(negedge clk); rinc=0;
        repeat(3) @(negedge clk);
        // random traffic including simultaneous read/write
        for(i=0;i<1500;i=i+1) begin
            @(negedge clk);
            winc=($urandom%3!=0); rinc=($urandom%3!=0); wdata=$urandom;
            if(i%300==0) rst_n=($urandom%12==0); else rst_n=1;
        end
        @(negedge clk); winc=0; rinc=0;
        repeat(5) @(negedge clk);
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
