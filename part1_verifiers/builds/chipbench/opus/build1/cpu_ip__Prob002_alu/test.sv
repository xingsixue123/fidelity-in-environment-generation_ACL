`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire  [31:0] ALUResult_ref;
    wire  [31:0] ALUResult_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_ALUResult = 0, errt_ALUResult = 0;

    RefModule  good1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref) );

    TopModule  top_module1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref)) begin   // reference X bits = don't care
                if (err_ALUResult == 0) errt_ALUResult = $time;
                err_ALUResult = err_ALUResult + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i, k;
        reg [31:0] corner [0:11];
        corner[0] = 32'h0; corner[1] = 32'h1; corner[2] = 32'hFFFFFFFF; corner[3] = 32'h80000000;
        corner[4] = 32'h7FFFFFFF; corner[5] = 32'h0000001F; corner[6] = 32'h00000020; corner[7] = 32'hFFFFFFE1;
        corner[8] = 32'h80000001; corner[9] = 32'h12345678; corner[10] = 32'hFFFFFFFE; corner[11] = 32'h00000010;
        SrcA = 0; SrcB = 0; Operation = 0;
        // all operations on every pair of corner values
        for (k = 0; k < 16; k = k + 1)
            for (i = 0; i < 144; i = i + 1) begin
                @(negedge clk);
                Operation = k; SrcA = corner[i / 12]; SrcB = corner[i % 12];
            end
        // random operands; equal operands and sign-boundary cases are mixed in
        repeat (6000) begin
            @(negedge clk);
            Operation = $urandom;
            SrcA = $urandom;
            case ($urandom % 6)
                0: SrcB = SrcA;
                1: SrcB = SrcA ^ 32'h80000000;
                2: SrcB = {$urandom, $urandom} ;          // arbitrary (upper shift bits set)
                3: SrcB = $urandom % 40;                  // small shift amounts / values
                default: SrcB = $urandom;
            endcase
            if ($urandom % 8 == 0) SrcA = corner[$urandom % 12];
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", err_ALUResult, errt_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
