`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,read_en=0,write_en=0;
logic [7:0] read_addr=0,write_addr=0; logic [3:0] write_data=0;
logic [3:0] ref_read_data,dut_read_data; int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown(ref_read_data)&&ref_read_data!==dut_read_data) begin if(!errors) $display("First mismatch re=%b we=%b ra=%h wa=%h",read_en,write_en,read_addr,write_addr); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(3000) @(posedge clk) begin
  read_en<=($urandom&3)!=0; write_en<=($urandom&3)!=0;
  read_addr<=$urandom_range(0,7); write_addr<=$urandom_range(0,7); write_data<=$urandom_range(0,15);
 end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.read_en,.write_en,.read_addr,.write_addr,.write_data,.read_data(ref_read_data));
TopModule dut_i(.clk,.rst_n,.read_en,.write_en,.read_addr,.write_addr,.write_data,.read_data(dut_read_data));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
