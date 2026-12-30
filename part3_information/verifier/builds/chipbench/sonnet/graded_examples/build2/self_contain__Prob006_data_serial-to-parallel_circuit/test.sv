`timescale 1ns/1ps
// Testbench for the 1-bit -> 6-bit serial-to-parallel converter. Inputs change after a clock edge (+1ns), all outputs of
// RefModule and TopModule are compared with !== 4ns and 9ns after every posedge plus extra points around async reset events.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg        rst_n, valid_a, data_a;
    wire       ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [5:0] data_b_r, data_b_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({ready_a_r, valid_b_r, data_b_r} !== {ready_a_d, valid_b_d, data_b_d}) begin
                errors = errors + 1;
                if (errors <= 5)
                    $display("MISMATCH t=%0t tag=%0d in(v=%b d=%b rst=%b) ref(rdy=%b vb=%b db=%b) dut(rdy=%b vb=%b db=%b)", $time, tag,
                             valid_a, data_a, rst_n, ready_a_r, valid_b_r, data_b_r, ready_a_d, valid_b_d, data_b_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    // async reset asserted at absolute offset o1 (ns after the last posedge, 1..6; immediately if already later),
    // pulse of 1ns if nedges==0 (touches no clock edge), otherwise held across 'nedges' edges and released at +o2 (1..7)
    task automatic async_reset(input integer o1, input integer nedges, input integer o2);
        real off, d;
        begin
            off = ($realtime - 5.0) - 10.0 * $floor(($realtime - 5.0) / 10.0);
            d = o1 - off;
            if (d > 0) #(d);
            rst_n = 0; #0.5 check(5); #0.5 check(6);
            if (nedges == 0) begin
                rst_n = 1; #0.5 check(7);
            end else begin
                cyc(nedges); #(o2); rst_n = 1; #0.5 check(7);
            end
        end
    endtask

    // random run. mode selects the valid_a statistics, prst = 1/prst async reset chance per cycle
    // pv: 0 = always valid, 1 = 1/2, 2 = 1/8, 3 = bursty (random run lengths), 4 = valid mostly (7/8)
    integer burst_left = 0; reg burst_val = 0;
    task automatic rand_run(input integer n, input integer pv, input integer prst, input integer dpat);
        integer i, nh;
        reg v, d;
        begin
            for (i = 0; i < n; i = i + 1) begin
                @(posedge clk); #1;
                case (pv)
                    0: v = 1'b1;
                    1: v = $urandom % 2;
                    2: v = ($urandom % 8) == 0;
                    3: begin
                        if (burst_left == 0) begin burst_val = ~burst_val; burst_left = 1 + ($urandom % ((burst_val) ? 20 : 40)); end
                        burst_left = burst_left - 1; v = burst_val;
                    end
                    default: v = ($urandom % 8) != 0;
                endcase
                case (dpat)
                    0: d = $urandom % 2;
                    1: d = 1'b1;
                    2: d = 1'b0;
                    3: d = i[0];
                    default: d = ($urandom % 8) == 0;
                endcase
                valid_a = v; data_a = d;
                if (!v && ($urandom % 2)) data_a = $urandom % 2;            // garbage while not valid
                if (($urandom % 4) == 0) begin                              // sometimes re-drive mid-cycle
                    #5 valid_a = ($urandom % 2) ? v : ($urandom % 2); data_a = $urandom % 2;
                    // value present at the edge is what counts; keep it consistent with the burst model loosely
                end
                if (prst > 0 && ($urandom % prst) == 0) begin
                    nh = $urandom % 4;
                    if (nh == 0) async_reset(1 + ($urandom % 6), 0, 1);
                    else         async_reset(1 + ($urandom % 6), nh, 1 + ($urandom % 7));
                end
            end
        end
    endtask

    integer i, k, m;
    initial begin
        rst_n = 0; valid_a = 1; data_a = 1;           // valid data presented during reset must be ignored
        cyc(3); #1 rst_n = 1;                          // release at +1; ready_a rises at the next edge
        // first edge after release: valid with data=1 (not received), then a clean word 0,1,0,0,1,1 (LSB first) ...
        data_a = 1; valid_a = 1;
        cyc(1); #1 data_a = 0;
        cyc(1); #1 data_a = 1;
        cyc(1); #1 data_a = 0;
        cyc(1); #1 data_a = 0;
        cyc(1); #1 data_a = 1;
        cyc(1); #1 data_a = 1;
        cyc(1); #1 valid_a = 0; data_a = 0;
        cyc(4);
        // every single word value, back-to-back and with one idle cycle between bits
        for (k = 0; k < 64; k = k + 1) begin
            for (m = 0; m < 6; m = m + 1) begin
                @(posedge clk); #1 valid_a = 1; data_a = k[m];
                if (k[0]) begin @(posedge clk); #1 valid_a = 0; data_a = ~k[m]; end
            end
            if (k % 3 == 0) begin @(posedge clk); #1 valid_a = 0; end
        end
        cyc(3);
        // directed: reset in the middle of a word at each position, followed by a full word
        for (k = 0; k < 6; k = k + 1) begin
            for (m = 0; m < k; m = m + 1) begin @(posedge clk); #1 valid_a = 1; data_a = 1; end
            @(posedge clk); #1 valid_a = 1; data_a = 0;
            async_reset(2 + k % 4, (k % 2), 1 + k % 7);
            valid_a = 1; data_a = 1;
            for (m = 0; m < 9; m = m + 1) begin @(posedge clk); #1 valid_a = 1; data_a = (m % 3 == 0); end
            valid_a = 0; cyc(2);
        end
        // synchronous-looking reset (assert +1, release +1) with valid data throughout, then continuous words
        for (k = 0; k < 8; k = k + 1) begin
            @(posedge clk); #1 rst_n = 0; valid_a = 1; data_a = 1; #1 check(8);
            cyc(1 + (k % 3)); #1 rst_n = 1; #1 check(9);
            for (m = 0; m < 14 + k; m = m + 1) begin @(posedge clk); #1 valid_a = 1; data_a = $urandom % 2; end
        end
        // long random runs
        rand_run(3000, 0, 0, 0);
        rand_run(3000, 1, 0, 0);
        rand_run(4000, 2, 0, 0);
        rand_run(4000, 3, 0, 0);
        rand_run(3000, 4, 0, 0);
        rand_run(2000, 0, 0, 1);
        rand_run(2000, 0, 0, 3);
        rand_run(2000, 1, 0, 4);
        rand_run(4000, 0, 40, 0);
        rand_run(4000, 1, 20, 0);
        rand_run(4000, 4, 15, 0);
        rand_run(6000, 3, 30, 0);
        rand_run(3000, 2, 10, 0);
        rand_run(3000, 0, 7, 0);
        rand_run(3000, 0, 3, 0);
        rand_run(6000, 4, 0, 0);
        valid_a = 0; cyc(5);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #50000000; $display("TIMEOUT"); $finish; end
endmodule
