`timescale 1ns/1ps
module tb;
reg clk=0,reset_n=0,inputReady=0;
reg drive=0; reg [15:0] supplied=0;
tri [15:0] data_ref,data_dut;
assign data_ref=drive?supplied:16'bz;
assign data_dut=drive?supplied:16'bz;
wire readM_ref,readM_dut;
wire [15:0] address_ref,address_dut,num_ref,num_dut,out_ref,out_dut;
RefModule reference(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_ref),.readM(readM_ref),.address(address_ref),.num_inst(num_ref),.output_port(out_ref));
TopModule candidate(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_dut),.readM(readM_dut),.address(address_dut),.num_inst(num_dut),.output_port(out_dut));
integer errors=0,samples=0,i,j,k,limit;
reg enabled=0,done=0,strict=1;
reg [31:0] rng=32'h56a78f12;
reg [15:0] memory[0:65535];
reg [15:0] transaction,old_num,mem_addr,mem_word;
function [31:0] rnd(input dummy);
begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);rnd=rng;end endfunction
function [15:0] rinst(input [1:0] rs,input [1:0] rt,input [1:0] rd,input [5:0] fn);
begin rinst={4'hf,rs,rt,rd,fn};end endfunction
function [15:0] iinst(input [3:0] op,input [1:0] rs,input [1:0] rt,input [7:0] imm);
begin iinst={op,rs,rt,imm};end endfunction
task check;
begin if(enabled) begin
 samples=samples+1;
 if(strict && {readM_ref,address_ref,num_ref,out_ref,data_ref} !== {readM_dut,address_dut,num_dut,out_dut,data_dut}) begin
  errors=errors+1;
  if(errors<=8) $display("CPU mismatch t=%0t instruction=%h PC expected=%h actual=%h count expected=%d actual=%d output expected=%h actual=%h",$time,transaction,address_ref,address_dut,num_ref,num_dut,out_ref,out_dut);
 end
end end endtask
task tick;
begin #2;check(); #2;clk=1; #1;check(); #4;clk=0; #1;check(); end endtask
task issue(input [15:0] inst);
integer wait_count,delay_count;
reg ismem;
begin
 transaction=inst; ismem=(inst[15:12]==7 || inst[15:12]==8);
 strict=1; drive=0; inputReady=0;
 // Fetch stalls must leave the PC and retirement count unchanged.
 delay_count=rnd(0)%4; repeat(delay_count) tick();
 if(readM_ref!==1 || readM_dut!==1) errors=errors+1;
 supplied=inst; drive=1; inputReady=1;
 if(ismem) strict=0;
 tick(); inputReady=0; drive=0;
 if(!ismem) begin
  #1;check(); tick(); // exactly one execute cycle
 end else begin
  old_num=num_ref; wait_count=0; #1; // settle the released inout bus
  // Ref waits in MEM; both designs must eventually present the same request.
  while(wait_count<12 && !((inst[15:12]==7 && readM_ref===1 && readM_dut===1 && address_ref===address_dut) ||
                         (inst[15:12]==8 && data_ref!==16'bz && data_dut!==16'bz && address_ref===address_dut))) begin tick(); wait_count=wait_count+1; end
  if(wait_count==12) errors=errors+1;
  mem_addr=address_ref; mem_word=data_ref;
  if(inst[15:12]==8 && data_dut!==mem_word) errors=errors+1;
  // Exercise delayed memory response while the request must remain stable.
  repeat(3) begin
   tick();
   if(address_dut!==mem_addr || num_dut!==old_num || (inst[15:12]==7 && readM_dut!==1) || (inst[15:12]==8 && data_dut!==mem_word)) errors=errors+1;
  end
  if(inst[15:12]==7) begin supplied=memory[mem_addr]; drive=1; end
  else memory[mem_addr]=mem_word;
  inputReady=1; tick(); inputReady=0; drive=0;
  wait_count=0;
  while(wait_count<12 && (num_ref!==old_num+16'd1 || num_dut!==old_num+16'd1)) begin tick();wait_count=wait_count+1;end
  if(wait_count==12) errors=errors+1;
  strict=1; #1;check();
 end
end endtask
initial begin
 for(i=0;i<65536;i=i+1) memory[i]=i^16'hca71;
 reset_n=0; repeat(2) tick(); enabled=1; #1;check();reset_n=1;#1;check();
 // Reset values and independent register addressing.
 for(i=0;i<4;i=i+1) issue(rinst(i,0,0,28));
 issue(iinst(6,0,0,8'h81)); issue(iinst(5,0,0,8'h45));
 issue(iinst(6,0,1,8'h7f)); issue(iinst(4,1,1,8'hff));
 issue(iinst(4,2,2,8'h07)); issue(iinst(6,0,3,8'h55));
 for(i=0;i<8;i=i+1) begin issue(rinst(0,1,2,i));issue(rinst(2,0,0,28));end
 // Every source/destination combination and a changing arithmetic stream.
 for(i=0;i<160;i=i+1) begin
  issue(rinst(rnd(0),rnd(0),rnd(0),i%8));
  for(j=0;j<4;j=j+1) issue(rinst(j,0,0,28));
 end
 for(i=0;i<120;i=i+1) begin
  // Avoid the provided Control's accidental func==WWD immediate alias.
  mem_word=rnd(0); if(mem_word[5:0]==28) mem_word[0]=1;
  issue(iinst(4+(i%3),rnd(0),rnd(0),mem_word[7:0]));
  for(j=0;j<4;j=j+1) issue(rinst(j,0,0,28));
 end
 // Conditional equality, positive branches, and PC-relative negative offsets.
 issue(iinst(6,0,0,0)); issue(iinst(4,0,1,5)); issue(iinst(4,0,2,5));
 issue(iinst(0,1,2,7)); issue(iinst(1,1,2,8'hfb));
 issue(iinst(0,0,1,9)); issue(iinst(1,0,1,8'hfd));
 issue(iinst(2,1,0,3)); issue(iinst(2,0,0,7)); issue(iinst(3,1,0,8'hfc));
 issue(16'h9ffe); issue(16'ha017); issue(rinst(3,0,0,28));
 // Register jump and link destinations are checked with WWD.
 issue(iinst(6,0,0,8'hc3)); issue(iinst(5,0,0,8'h21));
 issue(rinst(0,0,2,26)); issue(rinst(2,0,0,28)); issue(rinst(2,0,0,25));
 // Loads/stores, sign extension of addresses and dependent arithmetic.
 issue(iinst(6,0,0,0)); issue(iinst(4,0,0,64));
 for(i=0;i<12;i=i+1) begin
  issue(iinst(6,0,1,i*17)); issue(iinst(5,1,1,i+1));
  issue(iinst(8,0,1,i)); issue(iinst(7,0,2,i)); issue(rinst(2,0,0,28));
  issue(iinst(7,0,3,8'hf0+i)); issue(rinst(3,0,0,28));
 end
 // Asynchronous reset at a non-clock instant cancels pending fetch and state.
 reset_n=0; #1;check(); tick(); reset_n=1; #1;check();
 for(i=0;i<4;i=i+1) issue(rinst(i,0,0,28));
 done=1;$finish;
end
initial begin #100000000;$display("TIMEOUT");$finish;end
final begin if(!done) errors=errors+1;$display("Mismatches: %0d in %0d samples",errors,samples);end
endmodule
