`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [31:0] SrcA,
    output logic [31:0] SrcB,
    output logic [3:0] Operation
);
    initial begin
        SrcA = 32'b0;
        SrcB = 32'b0;
        Operation = 4'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            SrcA = $urandom();
            SrcB = $urandom();
            Operation = $urandom_range(0, 15);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            SrcA = $urandom();
            SrcB = $urandom();
            Operation = $urandom_range(0, 15);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    logic [31:0] ALUResult;
    logic [31:0] ALUResult_ref;
    logic [31:0] ALUResult_dut;


    stimulus_gen stim1 (
        .clk,
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation)

    );

    RefModule good1 (
        .clk(clk),
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(ALUResult_ref === ALUResult_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
