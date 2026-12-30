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
reg A,B,Ci;wire D_ref,Co_ref,D_dut,Co_dut;RefModule r(.*,.D(D_ref),.Co(Co_ref));TopModule u(.*,.D(D_dut),.Co(Co_dut));integer i;
initial begin for(i=0;i<8;i=i+1)begin {A,B,Ci}=i;#1;`CHECK(D)`CHECK(Co)end $finish;end final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
