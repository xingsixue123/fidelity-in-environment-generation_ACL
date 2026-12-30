`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg [1:0] wave_choice;
wire [4:0] wave_ref, wave_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({wave_ref} !== {wave_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{wave_ref},{wave_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 wave_choice=0;
 #17;
 rst_n=1;
 for(step=0;step<600;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 wave_choice=(step%90<30)?0:(step%90<60)?1:2;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
