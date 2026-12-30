`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [8:0] Cur_PC = 0;
    reg [31:0] Imm = 0;
    reg  JalrSel = 0;
    reg  Branch = 0;
    reg [31:0] AluResult = 0;
        wire [31:0] ref_PC_Imm;
    wire [31:0] dut_PC_Imm;
    wire [31:0] ref_PC_Four;
    wire [31:0] dut_PC_Four;
    wire [31:0] ref_BrPC;
    wire [31:0] dut_BrPC;
    wire  ref_PcSel;
    wire  dut_PcSel;

        RefModule ref_i (
            .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(ref_PC_Imm),
        .PC_Four(ref_PC_Four),
        .BrPC(ref_BrPC),
        .PcSel(ref_PcSel)
        );

        TopModule dut_i (
            .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(dut_PC_Imm),
        .PC_Four(dut_PC_Four),
        .BrPC(dut_BrPC),
        .PcSel(dut_PcSel)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_PC_Imm === 32'hx) && ref_PC_Imm !== dut_PC_Imm) stats_errors = stats_errors + 1;
        if (!(ref_PC_Four === 32'hx) && ref_PC_Four !== dut_PC_Four) stats_errors = stats_errors + 1;
        if (!(ref_BrPC === 32'hx) && ref_BrPC !== dut_BrPC) stats_errors = stats_errors + 1;
        if (!(ref_PcSel === 1'bx) && ref_PcSel !== dut_PcSel) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin
        #10 begin
            Cur_PC = $urandom;
            Imm = $urandom;
            JalrSel = $urandom;
            Branch = $urandom;
            AluResult = $urandom;
        end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
