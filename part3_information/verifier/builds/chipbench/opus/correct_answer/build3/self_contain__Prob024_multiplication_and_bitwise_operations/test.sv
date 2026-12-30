`timescale 1 ps/1 ps

// Combinational multiply by 0xFB: all 256 values of A, twice.
module tb();
    logic [7:0] A;
    wire [15:0] B_ref, B_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_B = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_B && B_ref !== 'x && B_ref !== B_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        A = 0;
        @(negedge clk); chk_en = 1;
        for (int k = 0; k < 256; k++) begin A = k; @(negedge clk); end
        repeat (256) begin A = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "B");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
