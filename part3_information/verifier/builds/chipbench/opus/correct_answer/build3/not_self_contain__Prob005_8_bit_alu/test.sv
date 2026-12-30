`timescale 1 ps/1 ps

// Combinational 8-bit ALU: corner operands (0, 1, 0x7F, 0x80, 0xFF) for every operation, then random.
module tb();
    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire [7:0] out_c_ref, out_c_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_out_c = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_out_c && out_c_ref !== 'x && out_c_ref !== out_c_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    logic [7:0] corner [0:5];
    initial begin corner[0] = 0; corner[1] = 1; corner[2] = 8'h7F; corner[3] = 8'h80; corner[4] = 8'hFF; corner[5] = 8'hAC; end

    initial begin : stimulus
        in_A = 0; in_B = 0; in_operation = 0;
        @(negedge clk); chk_en = 1;
        for (int op = 0; op < 4; op++)
            for (int i = 0; i < 6; i++)
                for (int j = 0; j < 6; j++) begin in_operation = op; in_A = corner[i]; in_B = corner[j]; @(negedge clk); end
        repeat (6000) begin in_operation = $urandom; in_A = $urandom; in_B = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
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
