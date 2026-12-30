`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [8:0] Cur_PC,
    output logic [31:0] Imm, AluResult,
    output logic JalrSel, Branch
);
    initial begin
        Cur_PC=0; Imm=0; AluResult=0; JalrSel=0; Branch=0;
        @(posedge clk);
        repeat (500) @(posedge clk) begin
            Cur_PC <= $urandom;
            Imm <= $urandom;
            AluResult <= $urandom;
            JalrSel <= $urandom;
            Branch <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [8:0] Cur_PC;
    logic [31:0] Imm, AluResult;
    logic JalrSel, Branch;
    logic [31:0] pci_r, pcf_r, br_r, pci_d, pcf_d, br_d;
    logic ps_r, ps_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .Cur_PC(Cur_PC), .Imm(Imm), .AluResult(AluResult),
                      .JalrSel(JalrSel), .Branch(Branch));
    RefModule #(.PC_W(9)) r(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
                            .AluResult(AluResult), .PC_Imm(pci_r), .PC_Four(pcf_r), .BrPC(br_r), .PcSel(ps_r));
    TopModule d(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch),
                .AluResult(AluResult), .PC_Imm(pci_d), .PC_Four(pcf_d), .BrPC(br_d), .PcSel(ps_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({pci_r,pcf_r,br_r,ps_r} !== {pci_d,pcf_d,br_d,ps_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
