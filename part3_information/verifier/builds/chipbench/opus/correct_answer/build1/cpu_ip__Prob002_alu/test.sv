`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [31:0] SrcA;
    reg  [31:0] SrcB;
    reg  [3:0] Operation;
    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_ALUResult = 0, errt_ALUResult = 0;
    reg en_ALUResult = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_ALUResult && (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref))) begin
                    if (err_ALUResult == 0) errt_ALUResult = $time;
                    err_ALUResult = err_ALUResult + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, op;
    function [31:0] rnd32;
        input integer dummy;
        reg [3:0] s;
        begin
            s = $random;
            case (s)
                0: rnd32 = 32'h0000_0000;
                1: rnd32 = 32'hFFFF_FFFF;
                2: rnd32 = 32'h8000_0000;
                3: rnd32 = 32'h7FFF_FFFF;
                4: rnd32 = 32'h0000_0001;
                5: rnd32 = {$random} % 64;
                6: rnd32 = -({$random} % 64);
                default: rnd32 = $random;
            endcase
        end
    endfunction
    initial begin
        // every operation with corner / random operands
        for (i = 0; i < 6000; i = i + 1) begin
            Operation = i % 16;
            SrcA = rnd32(0);
            SrcB = rnd32(0);
            if ((i % 7) == 0) SrcB = SrcA;                       // equal operands for compares
            if ((i % 11) == 0) SrcB = {$random} ;                // shift amounts with high bits set
            #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", err_ALUResult, errt_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
