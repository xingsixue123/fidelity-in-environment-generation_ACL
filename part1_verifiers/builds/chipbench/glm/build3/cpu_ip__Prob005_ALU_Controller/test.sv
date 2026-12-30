`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [1:0] ALUOp,
    output logic [6:0] Funct7,
    output logic [2:0] Funct3
);
    initial begin
        ALUOp = 2'b0;
        Funct7 = 7'b0;
        Funct3 = 3'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            ALUOp = $urandom_range(0, 3);
            Funct7 = $urandom_range(0, 127);
            Funct3 = $urandom_range(0, 7);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            ALUOp = $urandom_range(0, 3);
            Funct7 = $urandom_range(0, 127);
            Funct3 = $urandom_range(0, 7);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation;
    logic [3:0] Operation_ref;
    logic [3:0] Operation_dut;


    stimulus_gen stim1 (
        .clk,
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3)

    );

    RefModule good1 (
        .clk(clk),
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(Operation_ref === Operation_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
