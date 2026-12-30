`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire  [3:0] Operation_ref;
    wire  [3:0] Operation_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_Operation = 0, errt_Operation = 0;

    RefModule  good1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref) );

    TopModule  top_module1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref)) begin   // reference X bits = don't care
                if (err_Operation == 0) errt_Operation = $time;
                err_Operation = err_Operation + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        // exhaustive: 4 x 8 x 128
        for (i = 0; i < 4096; i = i + 1) begin
            @(negedge clk);
            {ALUOp, Funct3, Funct7} = i;
        end
        // the special Funct7 values once more, in random order
        repeat (500) begin
            @(negedge clk);
            ALUOp = $urandom; Funct3 = $urandom;
            case ($urandom % 3) 0: Funct7 = 7'b0100000; 1: Funct7 = 7'b0000000; default: Funct7 = $urandom; endcase
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", err_Operation, errt_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
