`timescale 1ns/1ps
// Testbench: 8.7x fractional divider (3 periods of 8 + 7 periods of 9 input cycles per 87-cycle super period,
// clk_out high for 4 input cycles at the start of every period, registered output).
// The prompt only says "rst is active low; clk_out is 0 while rst is low" (sync/async not specified): comparison is masked
// for 11 ns after reset asserts and reset is always held for >= 2 clock periods. Everything else is compared
// cycle-exactly: every output edge position, the high/low widths of every period, the 8/9 switching points and
// the restart phase after each reset release.
module tb;
    reg  clk_in = 0;
    always #5 clk_in = ~clk_in;       // posedge at 5, 15, ...

    reg  rst;
    wire out_ref, out_dut;

    RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out(out_ref));
    TopModule dut_i (.clk_in(clk_in), .rst(rst), .clk_out(out_dut));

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
                        $display("MISMATCH t=%0t rst=%b exp clk_out=%b got %b", $time, rst, out_ref, out_dut);
                end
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
        repeat (87 * 12) @(posedge clk_in);       // 12 full super periods (120 output periods)

        // reset released at each phase of the clock
        for (a = 1; a <= 9; a = a + 1) begin
            if (a != 5) begin
                do_reset(a, 20 + 2 * a);
                repeat (100) @(posedge clk_in);
            end
        end
        // reset at (nearly) every phase of the 87-cycle super period
        for (i = 0; i < 90; i = i + 2) begin
            repeat (i) @(posedge clk_in);
            do_reset(3, 25);
            repeat (15) @(posedge clk_in);          // first few output periods after each restart
            do_reset(8, 22);
            repeat (87 - i) @(posedge clk_in);
        end
        // a few more full super periods after a reset
        do_reset(2, 30);
        repeat (87 * 6) @(posedge clk_in);
        // random resets
        lf = 32'h8700_0017;
        for (i = 0; i < 120; i = i + 1) begin
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            w = 1 + lf[6:0];                 // 1..128 cycles
            a = 1 + (lf[9:7] % 9);
            if (a == 5) a = 6;
            h = 20 + lf[14:10];
            repeat (w) @(posedge clk_in);
            do_reset(a, h);
        end
        repeat (87 * 3) @(posedge clk_in);
        #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
