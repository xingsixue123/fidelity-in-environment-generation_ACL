`timescale 1 ps/1 ps

// Minimum of three, 2-cycle latency: random and corner inputs (ties, 0, 255, each input being the
// unique minimum), asynchronous resets asserted and released between clock edges (checked immediately).
module tb();
    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    wire [7:0] d_ref, d_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_d = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_d && d_ref !== 'x && d_ref !== d_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        rst_n = 0; a = 0; b = 0; c = 0;
        @(negedge clk); chk_en = 1;
        a = 8'd5; b = 8'd6; c = 8'd7;      // inputs during reset must not reach d
        repeat (2) @(negedge clk);
        #2 rst_n = 1;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            a = $urandom; b = $urandom; c = $urandom;
            case ($urandom_range(0, 7))
                0: b = a;
                1: begin b = a; c = a; end
                2: a = 8'd0;
                3: c = 8'd255;
                4: begin a = 8'd255; b = 8'd255; end
                default: ;
            endcase
            if ($urandom_range(0, 150) == 0) begin
                #2 rst_n = 0;
                repeat ($urandom_range(0, 2)) @(negedge clk);
                #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;   // away from the clock edge
            end
        end
        @(negedge clk);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "d");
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
