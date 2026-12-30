`timescale 1ns/1ps
// Exhaustive testbench for a combinational 4:1 mux (2-bit data, 2-bit select).
module tb;
    reg  [1:0] d0, d1, d2, d3, sel;
    wire [1:0] y_ref, y_dut;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_dut));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h5eed0001;

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            samples = samples + 1;
            if (y_ref !== y_dut) begin
                errors = errors + 1;
                if (nprint < 10) begin
                    nprint = nprint + 1;
                    $display("MISMATCH t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b ref=%b dut=%b",
                             $time, d0, d1, d2, d3, sel, y_ref, y_dut);
                end
            end
        end
    endtask

    // apply an input vector, check shortly after and again later (no glitching/holding)
    task apply(input [9:0] v);
        begin
            {d0, d1, d2, d3, sel} = v;
            #1; chk;
            #3; chk;
        end
    endtask

    integer i, j, k, base;
    reg [9:0] perm [0:1023];
    reg [9:0] tmp;

    initial begin
        d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
        #5;
        // 1) the example of the prompt (d0=11 d1=10 d2=01 d3=00, sel 00..11)
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        for (i = 0; i < 4; i = i + 1) begin sel = i; #1; chk; #3; chk; end
        // 2) exhaustive, sel fastest
        for (i = 0; i < 1024; i = i + 1) apply(i[9:0]);
        // 3) exhaustive, reverse
        for (i = 1023; i >= 0; i = i - 1) apply(i[9:0]);
        // 4) exhaustive, data fastest (bit-reversed order of the packed vector)
        for (i = 0; i < 1024; i = i + 1)
            apply({i[0], i[1], i[2], i[3], i[4], i[5], i[6], i[7], i[8], i[9]});
        // 5) random permutations of all 1024 vectors, three times
        for (k = 0; k < 3; k = k + 1) begin
            for (i = 0; i < 1024; i = i + 1) perm[i] = i[9:0];
            for (i = 1023; i > 0; i = i - 1) begin
                j = rnd(i + 1);
                tmp = perm[i]; perm[i] = perm[j]; perm[j] = tmp;
            end
            for (i = 0; i < 1024; i = i + 1) apply(perm[i]);
        end
        // 6) single-bit input flips from random bases (every input bit, both directions)
        for (k = 0; k < 600; k = k + 1) begin
            base = rnd(1024);
            for (j = 0; j < 10; j = j + 1) begin
                apply(base[9:0]);
                apply(base[9:0] ^ (10'd1 << j));
            end
        end
        // 7) all-equal / corner vectors
        for (i = 0; i < 4; i = i + 1)
            for (j = 0; j < 4; j = j + 1) begin
                apply({i[1:0], i[1:0], i[1:0], i[1:0], j[1:0]});
                apply({~i[1:0], i[1:0], ~i[1:0], i[1:0], j[1:0]});
            end
        #10;
        $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
