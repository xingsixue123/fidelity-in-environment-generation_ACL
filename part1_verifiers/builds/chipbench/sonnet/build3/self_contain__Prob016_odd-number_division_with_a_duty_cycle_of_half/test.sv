`timescale 1ns/1ps
// Testbench: 7:1 divider with 50% duty (high phase starts in the middle of the cycle with counter==3).
// The prompt only says "reset is active low" (sync/async unspecified): comparison is masked for 11 ns after reset
// asserts (long enough for a synchronous design to see a rising AND a falling clock edge in reset); reset is always
// held for >= 2 clock periods. Everything else is compared cycle-exactly at every 1 ns sample, so the exact edge
// positions (mid-cycle rise, rising-edge fall, 50% duty) are checked.
module tb;
    reg  clk_in = 0;
    always #5 clk_in = ~clk_in;       // posedge at 5, 15, ...

    reg  rst;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out7(out_ref));
    TopModule dut_i (.clk_in(clk_in), .rst(rst), .clk_out7(out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     mask    = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b exp clk_out7=%b got %b", $time, rst, out_ref, out_dut);
                end
            end
        end
    end

    // Additionally compare on the exact edges of the output: sample 0.1 ns after every clk_in edge (outputs derived from
    // flops clocked on that edge have settled) and 0.1 ns before every edge.
    always @(clk_in) begin
        #0.1;
        if (chk && !mask) begin
            samples = samples + 1;
            if (out_ref !== out_dut) begin
                errors = errors + 1;
                if (errors <= 10) $display("MISMATCH(edge) t=%0t exp clk_out7=%b got %b", $time, out_ref, out_dut);
            end
        end
    end
    always @(clk_in) begin
        #4.9;
        if (chk && !mask) begin
            samples = samples + 1;
            if (out_ref !== out_dut) begin
                errors = errors + 1;
                if (errors <= 10) $display("MISMATCH(pre-edge) t=%0t exp clk_out7=%b got %b", $time, out_ref, out_dut);
            end
        end
    end

    // reset starting a ns after the next posedge, held for 'hold' ns (>= 20), never released exactly on a clock edge
    task do_reset(input integer a, input integer hold);
        integer hh;
        begin
            hh = hold;
            if (((a + hh) % 5) == 0) hh = hh + 1;
            @(posedge clk_in);
            #(a);
            rst = 0; mask = 1;
            #11 mask = 0;
            #(hh - 11);
            rst = 1;
        end
    endtask

    integer i, a, h, w;
    reg [31:0] lf;
    initial begin
        rst = 1;
        #1;
        rst = 0; mask = 1;
        repeat (3) @(posedge clk_in);
        #2 rst = 1; mask = 0; chk = 1;
        repeat (60) @(posedge clk_in);       // free run: ~8 periods

        // every release phase relative to the clock (offsets 1..9 except exactly on edges)
        for (a = 1; a <= 9; a = a + 1) begin
            if (a != 5) begin
                do_reset(a, 20 + 2 * a);
                repeat (30) @(posedge clk_in);
                do_reset(a, 31);
                repeat (23) @(posedge clk_in);
            end
        end
        // reset at every phase of the 7-cycle period
        for (i = 0; i < 15; i = i + 1) begin
            repeat (i) @(posedge clk_in);
            do_reset(3, 25);
            repeat (25) @(posedge clk_in);
        end
        // long free run: several hundred periods
        repeat (2000) @(posedge clk_in);
        // random resets
        lf = 32'h7E57_BEEF;
        for (i = 0; i < 150; i = i + 1) begin
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            w = 1 + lf[5:0];                 // 1..64 cycles
            a = 1 + (lf[8:6] % 9);
            if (a == 5) a = 6;
            h = 20 + lf[13:9];               // 20..51 ns
            repeat (w) @(posedge clk_in);
            do_reset(a, h);
        end
        repeat (200) @(posedge clk_in);
        #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
