`timescale 1ns/1ps
module tb;
wire done0; wire [31:0] errors0,samples0;
Env_fifo_case #(.WIDTH(8),.DEPTH(16),.ID(0)) case0(done0,errors0,samples0);
wire done1; wire [31:0] errors1,samples1;
Env_fifo_case #(.WIDTH(13),.DEPTH(4),.ID(1)) case1(done1,errors1,samples1);
wire done2; wire [31:0] errors2,samples2;
Env_fifo_case #(.WIDTH(5),.DEPTH(32),.ID(2)) case2(done2,errors2,samples2);
initial begin wait(done0&&done1&&done2); #2; $finish; end
final $display("Mismatches: %0d in %0d samples",errors0+errors1+errors2,samples0+samples1+samples2);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
module Env_fifo_case #(parameter WIDTH=8,DEPTH=16,ID=0)(output reg done=0, output integer errors=0,samples=0);


integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg wclk=0;
reg rclk=0;
reg wrstn=0;
reg rrstn=0;
reg winc=0;
reg rinc=0;
reg [WIDTH-1:0] wdata=0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [WIDTH-1:0] rdata_ref, rdata_dut;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) reference(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
always #5 wclk=~wclk;
initial begin #2; forever #7 rclk=~rclk; end
reg read_seen=0,checking=0;
 always @(posedge rclk or negedge rrstn)
 if(!rrstn) read_seen<=0; else if(rinc&&!rempty_ref) read_seen<=1;
 task check; reg bad; begin
 if(checking&&!done) begin
 samples=samples+1;
 bad=(wfull_ref!==wfull_dut)||(rempty_ref!==rempty_dut);
 if(read_seen && wrstn && rrstn) bad=bad||(rdata_ref!==rdata_dut);
 if(bad) begin errors=errors+1; if(errors<8) $display("FIFO case %0d t=%0t full %b/%b empty %b/%b data %h/%h",ID,$time,wfull_dut,wfull_ref,rempty_dut,rempty_ref,rdata_dut,rdata_ref); end
 end end endtask
 always @(wclk or rclk) begin #1; check; end
integer phase=0,wr_cycle=0,rd_cycle=0;
 always @(negedge wclk) begin
 wr_cycle=wr_cycle+1;
 wdata=(wr_cycle*37)^(wr_cycle>>3)^(ID*91);
 if(!wrstn) winc=0;
 else case(phase)
 0:winc=0; 1:winc=1; 2:winc=0; 3:winc=1;
 4:winc=(wr_cycle%7<5); 5:winc=(wr_cycle%13<3); 6:winc=(wr_cycle%19<16);
 default:winc=0;
 endcase
 end
 always @(negedge rclk) begin
 rd_cycle=rd_cycle+1;
 if(!rrstn) rinc=0;
 else case(phase)
 0:rinc=1; 1:rinc=0; 2:rinc=1; 3:rinc=1;
 4:rinc=(rd_cycle%11<7); 5:rinc=(rd_cycle%17<15); 6:rinc=(rd_cycle%5<2);
 default:rinc=0;
 endcase
 end
 initial begin
 wrstn=1; rrstn=1;
 #1; wrstn=0; rrstn=0;
 #2; checking=1; check;
 #39; wrstn=1; #4; rrstn=1;
 #400; phase=1; #1200; phase=2; #1200; phase=3; #1600;
 phase=4; #10000; phase=5; #4000; phase=6; #4000;
 phase=7; #100; winc=0; rinc=0;
#2; wrstn=0; #3; rrstn=0; #1; check; #41; wrstn=1; #4; rrstn=1;
phase=1; #800; phase=2; #1000; phase=3; #2000; done=1;
end
endmodule

// Required support module, supplied verbatim in the FIFO specifications.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr,
 input [WIDTH-1:0] wdata, input rclk, input renc,
 input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
 always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
