`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;

    wire [3:0] Operation_ref;
    wire [3:0] Operation_dut;

    RefModule good1 (
        .ALUOp     (ALUOp),
        .Funct7    (Funct7),
        .Funct3    (Funct3),
        .Operation (Operation_ref)
    );

    TopModule top_module1 (
        .ALUOp     (ALUOp),
        .Funct7    (Funct7),
        .Funct3    (Funct3),
        .Operation (Operation_dut)
    );

    wire tb_match = (Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref));

    integer i;

    initial begin
        ALUOp = 2'b00; Funct3 = 3'b000; Funct7 = 7'b0000000;

        // Exhaustive test over all 4096 combinations of {ALUOp, Funct3, Funct7}
        for (i = 0; i < 4096; i = i + 1) begin
            @(posedge clk);
            {ALUOp, Funct3, Funct7} <= i[11:0];
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
