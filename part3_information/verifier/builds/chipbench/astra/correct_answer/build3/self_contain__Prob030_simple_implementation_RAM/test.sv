`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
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
reg clk=0;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [8-1:0] read_addr=0;
reg [8-1:0] write_addr=0;
reg [4-1:0] write_data=0;
wire [4-1:0] read_data_ref, read_data_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(read_data_ref) === 1'bx) || (read_data_dut !== read_data_ref))) begin bad=1; if(errors<8) $display("t=%0t read_data: got=%h expected=%h",$time,read_data_dut,read_data_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
read_en=1; for(i=0;i<8;i=i+1) begin read_addr=i; tick; end
for(i=0;i<16;i=i+1) for(j=0;j<8;j=j+1) begin
 write_en=1; read_en=1; write_addr=j; read_addr=j; write_data=i; tick;
 write_en=0; tick;
end
repeat(3000) begin read_en=rnd(); write_en=rnd(); read_addr=rnd()%8; write_addr=rnd()%8; write_data=rnd(); tick; end
write_en=0; reset_dut; read_en=1; for(i=0;i<8;i=i+1) begin read_addr=i; tick; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
