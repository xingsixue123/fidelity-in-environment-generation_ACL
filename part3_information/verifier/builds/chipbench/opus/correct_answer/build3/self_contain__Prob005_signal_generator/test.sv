`timescale 1 ps/1 ps

// Signal generator: long runs of each waveform, frequent switches between waveforms at arbitrary points
// (never to the square wave while wave = 20, whose continuation is ambiguous; wave_choice = 3 never used),
// asynchronous resets with any waveform selected (checked immediately).
module tb();
    logic rst_n;
    logic [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_wave = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_wave && wave_ref !== 'x && wave_ref !== wave_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask
    task automatic choose(input logic [1:0] c);
        if (c == 2'd0 && wave_choice != 2'd0 && wave_ref == 5'd20) c = 2'd1 + $urandom_range(0, 1);
        wave_choice = c;
    endtask

    initial begin : stimulus
        rst_n = 0; wave_choice = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (75) @(negedge clk);                  // square from reset
        choose(1); repeat (50) @(negedge clk);
        choose(2); repeat (60) @(negedge clk);
        choose(0); repeat (45) @(negedge clk);
        choose(2); repeat (50) @(negedge clk);
        choose(1); repeat (30) @(negedge clk);
        repeat (300) begin
            case ($urandom_range(0, 5))
                0: choose($urandom_range(0, 2));
                1: begin choose($urandom_range(0, 2)); repeat ($urandom_range(1, 3)) @(negedge clk); choose($urandom_range(0, 2)); end
                2: if ($urandom_range(0, 5) == 0) begin wave_choice = $urandom_range(0, 2); async_reset($urandom_range(0, 2)); end
                default: ;
            endcase
            repeat ($urandom_range(1, 45)) @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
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
