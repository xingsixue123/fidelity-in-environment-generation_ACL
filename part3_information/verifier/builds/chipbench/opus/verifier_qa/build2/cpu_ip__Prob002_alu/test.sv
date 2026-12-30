`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    function automatic logic [31:0] rv();
        case ($urandom_range(0, 9))
            0: rv = 32'h0;
            1: rv = 32'hFFFFFFFF;
            2: rv = 32'h80000000;
            3: rv = 32'h7FFFFFFF;
            4: rv = $urandom_range(0, 40);
            5: rv = 32'hFFFFFFFF - $urandom_range(0, 40);
            default: rv = $urandom;
        endcase
    endfunction
    logic [31:0] tmpa;
    function automatic logic [3:0] rop();
        logic [3:0] o;
        o = $urandom_range(0, 14);
        rop = (o >= 4'd11) ? o + 4'd1 : o;    // never 4'b1011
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

    int clocks = 0;
    int errors = 0;
    int errors_ALUResult = 0;
    int errortime_ALUResult = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref)) begin
            if (errors_ALUResult == 0) errortime_ALUResult = $time;
            errors_ALUResult++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        for (int op = 0; op < 16; op++) begin
            if (op != 11) begin
                repeat (60) @(posedge clk) begin
                    Operation <= op[3:0];
                    tmpa = rv();
                    SrcA <= tmpa;
                    SrcB <= ($urandom_range(0, 5) == 0) ? tmpa : rv();
                end
                for (int sh = 0; sh < 32; sh++) @(posedge clk) begin
                    Operation <= op[3:0];
                    SrcA <= ($urandom_range(0, 1)) ? 32'h80000001 : $urandom;
                    SrcB <= {$urandom_range(0, 1) ? 27'h0 : 27'($urandom), sh[4:0]};
                end
            end
        end
        repeat (1000) @(posedge clk) begin
            Operation <= rop();
            tmpa = rv();
            SrcA <= tmpa;
            SrcB <= ($urandom_range(0, 7) == 0) ? tmpa : rv();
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
