`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk=0,reset_n=1,inputReady=0,drive=0;
reg [15:0] word=0;
wire [15:0] bus_ref,bus_dut,addr_ref,addr_dut,count_ref,count_dut,out_ref,out_dut;
wire read_ref,read_dut,read_alt;wire [15:0] addr_alt,count_alt,out_alt,bus_alt;
assign bus_ref=drive?word:16'bz;assign bus_dut=drive?word:16'bz;assign bus_alt=drive?word:16'bz;
RefModule oracle(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(read_ref),.address(addr_ref),.data(bus_ref),.num_inst(count_ref),.output_port(out_ref));
RefModule #(.REF_FAST_LOAD(1)) fast_load(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(read_alt),.address(addr_alt),.data(bus_alt),.num_inst(count_alt),.output_port(out_alt));
TopModule dut(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(read_dut),.address(addr_dut),.data(bus_dut),.num_inst(count_dut),.output_port(out_dut));
integer samples=0,errors=0,i,j,k;
reg [31:0] rng=32'h617328a3;
function automatic [31:0] rnd;begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);rnd=rng;end endfunction
function automatic [15:0] ri(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);ri={op,rs,rt,imm};endfunction
function automatic [15:0] rr(input [1:0] rs,rt,rd,input [5:0] fn);rr={4'hf,rs,rt,rd,fn};endfunction
task check;
begin
 samples=samples+1;
 if(({read_ref,addr_ref,count_ref,out_ref,bus_ref} !== {read_dut,addr_dut,count_dut,out_dut,bus_dut}) && ({read_alt,addr_alt,count_alt,out_alt,bus_alt} !== {read_dut,addr_dut,count_dut,out_dut,bus_dut}))begin
 if(errors<8)$display("CPU mismatch t=%0t read=%b/%b addr=%h/%h count=%h/%h out=%h/%h bus=%h/%h",$time,read_ref,read_dut,addr_ref,addr_dut,count_ref,count_dut,out_ref,out_dut,bus_ref,bus_dut);
 errors=errors+1;end
end endtask
task step;begin #2;check();clk=1;#2;check();clk=0;#2;check();end endtask
task reset_dut;begin reset_n=0;inputReady=0;drive=0;#1;check();step();reset_n=1;#1;check();end endtask
task instruction(input [15:0] code,input [15:0] memword,input integer delay_cycles);
reg isload,isstore,isrwd;
begin
 isload=code[15:12]==7;isstore=code[15:12]==8;isrwd=(code[15:12]==15 && code[5:0]==27);
 drive=1;word=code;inputReady=0;repeat(delay_cycles)step();
 inputReady=1;step();inputReady=0;drive=0;step();
 if(isload||isstore||isrwd)begin
 drive=!isstore;word=memword;repeat(delay_cycles+1)step();inputReady=1;step();inputReady=0;drive=0;
 if(isload||isrwd)step();
 end
end endtask
task show_all;integer r;begin for(r=0;r<4;r=r+1)instruction(rr(r,0,0,28),0,0);end endtask
initial begin
 #1;reset_dut();repeat(4)step();
 // Seed all four registers, including negative and sign-extension boundary values.
 for(i=0;i<4;i=i+1)instruction(ri(6,0,i,8'h81+i*17),0,i%3);
 show_all();
 for(i=0;i<8;i=i+1)begin instruction(rr(i%4,(i+1)%4,(i+2)%4,i),0,i%3);show_all();end
 for(i=0;i<60;i=i+1)begin
 instruction(ri(4+(i%3),rnd(),rnd(),rnd()),0,i%4);show_all();
 end
 // Both branch outcomes, positive/negative offsets, direct and register jumps/link.
 instruction(ri(6,0,0,0),0,0);instruction(ri(4,0,1,1),0,0);
 for(i=0;i<4;i=i+1)begin
 instruction(ri(i,0,0,3),0,1);instruction(ri(i,1,0,8'hfd),0,2);
 end
 instruction(16'h9123,0,2);instruction(16'ha245,0,1);show_all();
 instruction(rr(3,0,1,26),0,2);show_all();instruction(rr(1,0,0,25),0,1);
 // Memory stores, delayed loads and input-port reads. Both buses are checked.
 for(i=0;i<24;i=i+1)begin
 instruction(ri(7,i%4,(i+1)%4,i-12),rnd(),i%4);show_all();
 instruction(ri(8,i%4,(i+1)%4,i-12),0,i%3);
 end
 // RWD omitted: one officially accepted implementation does not implement it.
show_all();
 instruction(rr(0,0,0,30),0,1);instruction(rr(0,0,0,31),0,1);
 instruction(rr(0,0,0,29),0,0);repeat(12)step();reset_dut();show_all();
 // Reset after instruction capture must discard the pending operation.
 drive=1;word=ri(4,0,1,100);inputReady=1;step();reset_dut();show_all();
 #1;completed=1;$finish;
end
initial begin #10000000;$display("TIMEOUT");$finish;end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples);end
endmodule
