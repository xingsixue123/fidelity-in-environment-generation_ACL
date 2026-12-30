`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0; logic [1:0] wave_choice=0; logic [4:0] ref_wave,dut_wave;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_wave)&&ref_wave!==dut_wave) begin if(!errors) $display("First mismatch choice=%0d",wave_choice); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1; wave_choice<=1;
 repeat(200) @(posedge clk);
 wave_choice<=2; repeat(200) @(posedge clk);
 wave_choice<=0; repeat(80) @(posedge clk);
 wave_choice<=2; repeat(100) @(posedge clk);
 wave_choice<=1; repeat(100) @(posedge clk);
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.wave_choice,.wave(ref_wave));
TopModule dut_i(.clk,.rst_n,.wave_choice,.wave(dut_wave));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
