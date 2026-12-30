`timescale 1 ps/1 ps

// 0110 detector with data_valid: random valid/data streams with the sequence inserted often (also
// with invalid cycles in between, back to back, and with an invalid cycle in the accept cycle).
// The reset is not specified as synchronous or asynchronous: rst_n is held low across at least one rising edge and
// released between edges; match is checked to be 0 whenever rst_n is low (stated in the output logic).
module tb();
    logic rst_n;
    logic data;
    logic data_valid;
    wire match_ref, match_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_match = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_match && match_ref !== 'x && match_ref !== match_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic send_bit(input logic b);
        while ($urandom_range(0, 3) == 0) begin data_valid = 0; data = $urandom; @(negedge clk); end
        data_valid = 1; data = b; @(negedge clk);
    endtask
    task automatic send(input logic [3:0] p);
        for (int i = 3; i >= 0; i--) send_bit(p[i]);
    endtask

    initial begin : stimulus
        rst_n = 0; data = 0; data_valid = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        @(negedge clk);
        repeat (2500) begin
            case ($urandom_range(0, 11))
                0, 1, 2: send(4'b0110);
                3: begin send(4'b0110); data_valid = 0; data = $urandom; @(negedge clk); end
                4: begin send(4'b0110); send_bit(0); send_bit(1); send_bit(1); send_bit(0); end
                5: send(4'b0110 ^ (4'h1 << $urandom_range(0, 3)));
                6: if ($urandom_range(0, 4) == 0) begin
                       #2 rst_n = 0; data_valid = $urandom; data = $urandom;
                       repeat ($urandom_range(1, 3)) @(negedge clk);
                       #3 rst_n = 1;
                   end
                default: begin data_valid = $urandom; data = $urandom; @(negedge clk); end
            endcase
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
