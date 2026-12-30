`timescale 1ps/1ps
module tb;
`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif
reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg reset_n,inputReady;wire readM_ref,readM_dut;wire[15:0]address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;wire[15:0]data;
reg[15:0]memory[0:65535];integer i;
RefModule r(.readM(readM_ref),.address(address_ref),.data,.inputReady,.reset_n,.clk,.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule d(.readM(readM_dut),.address(address_dut),.data,.inputReady,.reset_n,.clk,.num_inst(num_inst_dut),.output_port(output_port_dut));
assign data=readM_ref?memory[address_ref]:readM_dut?memory[address_dut]:16'bz;
task check_output;begin tb_samples=tb_samples+1;if(output_port_ref!==output_port_dut)begin tb_errors=tb_errors+1;if(tb_errors<5)$display("Output port mismatch at %0t ref=%h dut=%h",$time,output_port_ref,output_port_dut);end end endtask
initial begin for(i=0;i<65536;i=i+1)memory[i]=16'h900d;
memory[0]=16'h6000;memory[1]=16'h4105;memory[2]=16'h4203;memory[3]=16'hf6c0;memory[4]=16'hfc1c;memory[5]=16'hf681;memory[6]=16'hf6c3;
memory[7]=16'h5f0f;memory[8]=16'h1501;memory[9]=16'h4063;memory[10]=16'h900c;memory[11]=16'h4058;memory[12]=16'hf81c;memory[13]=16'h900c;
reset_n=0;inputReady=1;#2;`CHECK(readM)`CHECK(address)`CHECK(num_inst)check_output;repeat(2)@(posedge clk);@(negedge clk);reset_n=1;
for(i=0;i<700;i=i+1)begin inputReady=($urandom%5)!=0;if(i==250)reset_n=0;if(i==252)reset_n=1;@(posedge clk);#1;`CHECK(readM)`CHECK(address)`CHECK(num_inst)check_output;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
