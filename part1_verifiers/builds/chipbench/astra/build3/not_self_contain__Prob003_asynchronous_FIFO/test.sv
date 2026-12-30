`timescale 1ns/1ps
module tb;
wire [2:0] done;
wire signed [31:0] e0,e1,e2,s0,s1,s2;
tb_env_fifo_case #(.DEPTH(16),.WIDTH(8),.SEED(1)) a(done[0],e0,s0);
tb_env_fifo_case #(.DEPTH(4),.WIDTH(5),.SEED(2)) b(done[1],e1,s1);
tb_env_fifo_case #(.DEPTH(32),.WIDTH(13),.SEED(3)) c(done[2],e2,s2);
initial begin wait(&done);#2;$finish;end
initial begin #2000000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",e0+e1+e2,s0+s1+s2);
endmodule
module tb_env_fifo_case #(parameter DEPTH=16,WIDTH=8,SEED=1)(output reg done=0,output integer errors=0,output integer samples=0);
reg wclk=0,rclk=0,wrstn=1,rrstn=1;always #5 wclk=~wclk;initial begin #3;forever #7 rclk=~rclk;end
reg winc=0,rinc=0;reg [WIDTH-1:0] wdata=0;
wire wfull_ref,wfull_dut,rempty_ref,rempty_dut;
wire [WIDTH-1:0] rdata_ref,rdata_dut;
reg checking=0,known_data=0;
integer i,j;
reg [31:0] random_state=32'h9186cd2a+SEED;
function [31:0] rnd;
begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rnd=random_state;end
endfunction
RefModule #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ref_model (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule #(.DEPTH(DEPTH),.WIDTH(WIDTH)) dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
always @(posedge rclk or negedge rrstn)
if(!rrstn) known_data<=0;else if(rinc && !rempty_ref) known_data<=1;
task check;
reg bad;
begin if(checking) begin
bad=(wfull_dut !== wfull_ref)||(rempty_dut !== rempty_ref);
if(known_data && rdata_dut !== rdata_ref) bad=1;
samples=samples+1;if(bad) begin errors=errors+1;if(errors<=5) $display("FIFO DEPTH=%0d WIDTH=%0d mismatch at %0t",DEPTH,WIDTH,$time);end
end end
endtask
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin #1;check;end
task reset_fifo;
begin
winc=0;rinc=0;#2;wrstn=0;rrstn=0; #2;checking=1;check;
#29;checking=1;check;wrstn=1;#2;rrstn=1;
@(negedge wclk);#1;
end
endtask
initial begin
reset_fifo;
repeat(4) @(negedge wclk);
// Empty reads, fill through overflow, drain through underflow, repeated wraps.
for(j=0;j<5;j=j+1) begin
@(negedge rclk);#1;rinc=1;repeat(DEPTH+4) @(negedge rclk);rinc=0;
for(i=0;i<DEPTH*3;i=i+1) begin @(negedge wclk);#1;winc=1;wdata=rnd();end
@(negedge wclk);#1;winc=0;
repeat(8) @(negedge rclk);
if(wfull_dut !== 1) errors=errors+1;
@(negedge wclk);#1;winc=1;rinc=1;
repeat(DEPTH*2) begin @(negedge wclk);#1;wdata=rnd();end
winc=0;repeat(DEPTH*3+8) @(negedge rclk);rinc=0;
repeat(8) @(negedge wclk);if(rempty_dut !== 1) errors=errors+1;
end
// Independently scheduled bursts exercise all clock-domain phases.
fork
begin
for(i=0;i<1800;i=i+1) begin @(negedge wclk);#1;winc=(rnd()%4!=0);wdata=rnd();end
@(negedge wclk);#1;winc=0;
end
begin
for(j=0;j<1700;j=j+1) begin @(negedge rclk);#1;rinc=(rnd()%3!=0);end
@(negedge rclk);#1;rinc=0;
end
join
repeat(8) @(negedge wclk);reset_fifo;
// Simultaneous operations at empty and full, plus final known data.
winc=1;rinc=1;repeat(DEPTH*6) begin @(negedge wclk);#1;wdata=rnd();end
winc=0;repeat(DEPTH*3+8) @(negedge rclk);rinc=0;
#2;check;done=1;checking=0;
end
endmodule
// Supplied module required by the FIFO prompts; intentionally in the harness.
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
