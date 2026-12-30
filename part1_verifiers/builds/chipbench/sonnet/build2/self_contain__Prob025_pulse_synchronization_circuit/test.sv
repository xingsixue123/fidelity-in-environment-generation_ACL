// Testbench for the clk_fast -> clk_slow pulse synchroniser (async active-low reset).
// Time grid (no timescale; all delays are integers; every clock edge / stimulus event is at a multiple of 4):
//   clk_fast: period 40, posedge at 8,48,88,...       (P = fast posedge)
//   clk_slow: period 400 (10x slower); its phase is re-programmed several times while rst_n is low, so that the
//             slow edge lands at many different offsets relative to the fast edge. Slow edges never coincide
//             with a fast edge, a data_in change (P+8) or a reset change (P+16).
//   data_in changes at P+8 (so it is sampled, as a level, by the next fast edge); rst_n changes at P+16.
//   The outputs are compared every 4 time units at t = 3 mod 4 (>= 3 units away from every event, so even a
//   candidate with small #delays on its outputs is sampled safely): the whole waveform of data_out is compared,
//   including its exact start and end relative to the slow edges.
module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    reg rst_n, data_in;
    wire out_ref, out_dut;

    integer errors  = 0;
    integer samples = 0;
    integer slow_shift = 0;
    reg     cmp_en = 0;
    integer ph, seg, d, k, g, w;

    initial begin
        #8;
        forever begin clk_fast = 1; #20; clk_fast = 0; #20; end
    end

    // slow clock with run-time re-programmable phase (shift is applied in the low phase)
    initial begin
        #4;                                      // first posedge at t=4 (4 mod 40)
        forever begin
            clk_slow = 1; #200;
            clk_slow = 0; #200;
            if (slow_shift != 0) begin #(slow_shift); slow_shift = 0; end
        end
    end

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(out_dut));

    // sampler: t = 3 mod 4
    initial begin
        #3;
        forever begin
            if (cmp_en) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b data_in=%b data_out ref=%b dut=%b", $time, rst_n, data_in, out_ref, out_dut);
                end
            end
            #4;
        end
    end

    // ---- stimulus helpers (all aligned to the fast clock) ----
    task automatic fast(input integer n);
        begin repeat (n) @(posedge clk_fast); end
    endtask

    // data_in high for `width` consecutive fast edges (level sampling); returns at P+8 after the last sampling edge
    task automatic pulse(input integer width);
        begin
            @(posedge clk_fast); #8 data_in = 1;
            repeat (width) @(posedge clk_fast);
            #8 data_in = 0;
        end
    endtask

    task automatic rst_assert;  begin @(posedge clk_fast); #16 rst_n = 0; end endtask
    task automatic rst_release; begin @(posedge clk_fast); #16 rst_n = 1; end endtask
    // reset pulse that contains no clock posedge at all (P+16 .. P+20)
    task automatic rst_glitch;  begin @(posedge clk_fast); #16 rst_n = 0; #4 rst_n = 1; end endtask

    // re-program the slow clock phase (needs a reset window: >= 3 slow periods)
    task automatic reprogram(input integer amt);
        begin
            rst_assert;
            slow_shift = amt;
            fast(70);              // > 3 slow periods with reset low (data_in idle)
            // a pulse while reset is low must be ignored
            pulse(1);
            fast(30);
            rst_release;
            fast(30);
        end
    endtask

    initial begin
        rst_n = 1; data_in = 0;
        #2 rst_n = 0;                     // genuine falling edge
        #12 cmp_en = 1;                   // data_out must be 0 from now on (first sample at t=15)
        fast(40);                         // reset held low through several slow edges
        pulse(1); fast(20);               // ignored during reset
        rst_release;
        fast(60);

        for (seg = 0; seg < 6; seg = seg + 1) begin
            // ---- a) single-cycle pulses with random spacing (>= 40 fast cycles apart) ----
            for (k = 0; k < 14; k = k + 1) begin
                pulse(1);
                fast(40 + ($urandom % 30));
            end
            // consecutive-edge pulses: pulse spacing exactly 40..49 so slow phase relation sweeps
            for (k = 0; k < 10; k = k + 1) begin
                pulse(1);
                fast(40 + k);
            end
            // ---- b) level (not edge) sampling: data_in high for 2 and 3 consecutive fast edges ----
            pulse(2); fast(60);
            pulse(3); fast(60);
            pulse(1); fast(45);
            pulse(2); fast(50);
            // ---- c) reset in flight: reset (held) d fast cycles after a pulse ----
            for (d = 1; d <= 40; d = d + 3) begin
                pulse(1);
                fast(d);
                rst_assert;
                fast(26);
                if (d % 2) pulse(1);          // pulse while in reset: ignored
                fast(26);
                rst_release;
                fast(50);
            end
            // ---- d) async glitch reset (no edge inside) d cycles after a pulse ----
            for (d = 1; d <= 40; d = d + 2) begin
                pulse(1);
                fast(d);
                rst_glitch;
                fast(50);
                pulse(1);                     // the synchroniser must still work after the glitch
                fast(55);
            end
            // ---- e) pulses right after a reset release (first fast edge after release samples data_in) ----
            for (d = 0; d < 6; d = d + 1) begin
                rst_assert; fast(30);
                @(posedge clk_fast); #8 data_in = 1;   // data_in goes high while rst_n is still low
                rst_release;                           // reset released at P+16; the edge that follows samples data_in=1 -> real pulse
                @(posedge clk_fast); #8 data_in = 0;
                fast(d * 3 + 1);
                pulse(1);
                fast(45);
            end
            // next slow clock phase (slow edge phase mod 40: 4 -> 12 -> 20 -> 32 -> 36 -> 0 -> 4)
            case (seg)
                0: reprogram(8);
                1: reprogram(8);
                2: reprogram(12);
                3: reprogram(4);
                4: reprogram(4);
                default: reprogram(4);
            endcase
        end
        fast(60);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #2000000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
