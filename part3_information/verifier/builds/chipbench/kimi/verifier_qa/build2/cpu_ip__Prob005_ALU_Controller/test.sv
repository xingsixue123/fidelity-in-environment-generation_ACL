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
reg[1:0]ALUOp;reg[6:0]Funct7;reg[2:0]Funct3;wire[3:0]Operation_ref,Operation_dut;
RefModule r(.*,.Operation(Operation_ref));TopModule d(.*,.Operation(Operation_dut));
integer a,f,t;initial begin for(a=0;a<4;a=a+1)for(f=0;f<128;f=f+1)for(t=0;t<8;t=t+1)begin ALUOp=a;Funct7=f;Funct3=t;#1;`CHECK(Operation)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
