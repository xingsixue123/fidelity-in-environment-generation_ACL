`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [6:0] Opcode
);
    initial begin
        Opcode = 7'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            Opcode = $urandom_range(0, 127);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            Opcode = $urandom_range(0, 127);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [6:0] Opcode;
    logic ALUSrc;
    logic MemtoReg;
    logic RegWrite;
    logic MemRead;
    logic MemWrite;
    logic [1:0] ALUOp;
    logic Branch;
    logic JalrSel;
    logic [1:0] RWSel;
    logic ALUSrc_ref;
    logic MemtoReg_ref;
    logic RegWrite_ref;
    logic MemRead_ref;
    logic MemWrite_ref;
    logic [1:0] ALUOp_ref;
    logic Branch_ref;
    logic JalrSel_ref;
    logic [1:0] RWSel_ref;
    logic ALUSrc_dut;
    logic MemtoReg_dut;
    logic RegWrite_dut;
    logic MemRead_dut;
    logic MemWrite_dut;
    logic [1:0] ALUOp_dut;
    logic Branch_dut;
    logic JalrSel_dut;
    logic [1:0] RWSel_dut;


    stimulus_gen stim1 (
        .clk,
        .Opcode(Opcode)

    );

    RefModule good1 (
        .clk(clk),
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(ALUSrc_ref === ALUSrc_dut && MemtoReg_ref === MemtoReg_dut && RegWrite_ref === RegWrite_dut && MemRead_ref === MemRead_dut && MemWrite_ref === MemWrite_dut && ALUOp_ref === ALUOp_dut && Branch_ref === Branch_dut && JalrSel_ref === JalrSel_dut && RWSel_ref === RWSel_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
