`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_ALUResult = 0;
    int errortime_ALUResult = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    logic [31:0] ALUResult_ref;
    logic [31:0] ALUResult_dut;

    function automatic logic [31:0] pick();
        case ($urandom % 10)
            0: return 32'h0;
            1: return 32'h1;
            2: return 32'hffffffff;
            3: return 32'h80000000;
            4: return 32'h7fffffff;
            5: return 32'($urandom % 64);
            6: return 32'h80000000 | 32'($urandom % 16);
            default: return $urandom;
        endcase
    endfunction
    function automatic logic [3:0] pickop();
        logic [3:0] o;
        do o = 4'($urandom); while (o == 4'b1011);
        return o;
    endfunction

    RefModule good1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref) );

    TopModule top_module1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut) );

    wire tb_match = (ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref))) begin
            if (errors_ALUResult == 0) errortime_ALUResult = $time;
            errors_ALUResult++;
        end
    end

    initial begin
        SrcA <= 32'h0; SrcB <= 32'h0; Operation <= 4'b0000;
        // each operation on directed operand pairs
        for (int op = 0; op < 16; op++) if (op != 11) begin
            @(posedge clk) begin Operation <= op[3:0]; SrcA <= 32'h12345678; SrcB <= 32'h12345678; end
            @(posedge clk) begin SrcA <= 32'h80000000; SrcB <= 32'h00000001; end
            @(posedge clk) begin SrcA <= 32'h00000001; SrcB <= 32'h80000000; end
            @(posedge clk) begin SrcA <= 32'hfffffff0; SrcB <= 32'h00000024; end
            @(posedge clk) begin SrcA <= 32'h7fffffff; SrcB <= 32'hffffffff; end
            @(posedge clk) begin SrcA <= 32'hffffffff; SrcB <= 32'h7fffffff; end
            @(posedge clk) begin SrcA <= 32'hdeadbeef; SrcB <= 32'hffffffe1; end
            @(posedge clk) begin SrcA <= 32'h8000f00f; SrcB <= 32'h0000001f; end
            @(posedge clk) begin SrcA <= 32'h0; SrcB <= 32'h0; end
        end
        repeat (3000) @(posedge clk) begin
            Operation <= pickop();
            SrcA <= pick();
            SrcB <= ($urandom % 8 == 0) ? SrcA : pick();
        end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errors_ALUResult, errortime_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
