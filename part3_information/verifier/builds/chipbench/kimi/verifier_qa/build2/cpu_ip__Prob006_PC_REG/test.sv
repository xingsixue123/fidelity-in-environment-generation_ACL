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
reg rst,flush,branch_flag_i;reg[5:0]stall;reg[31:0]new_pc,branch_target_address_i;wire[31:0]pc_ref,pc_dut;wire ce_ref,ce_dut;
RefModule r(.*,.pc(pc_ref),.ce(ce_ref));TopModule d(.*,.pc(pc_dut),.ce(ce_dut));
integer i;initial begin rst=1;stall=0;flush=0;branch_flag_i=0;new_pc=0;branch_target_address_i=0;repeat(2)@(posedge clk);#1 rst=0;
@(posedge clk);#1;`CHECK(pc)`CHECK(ce)for(i=0;i<1000;i=i+1)begin @(negedge clk);stall=$urandom;flush=($urandom%5)==0;branch_flag_i=($urandom%3)==0;new_pc=$urandom;branch_target_address_i=$urandom;@(posedge clk);#1;`CHECK(pc)`CHECK(ce)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
