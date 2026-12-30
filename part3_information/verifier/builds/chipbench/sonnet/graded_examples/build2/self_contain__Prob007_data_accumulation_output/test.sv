`timescale 1ns/1ps
// Testbench for the 4-byte accumulator with valid/ready handshakes.
// The prompt does not say whether rst_n is synchronous or asynchronous and does not give values during reset, so:
//  - resets are only driven at +1ns after a posedge, held for 1..3 edges, released at +1ns after a posedge;
//  - nothing is compared from the reset assertion until the first clock edge in reset has passed;
//  - ready_a is not compared while rst_n is low; data_out is not compared from reset until the first byte is received
//    after reset (value before the first byte is not specified).
// Everything else (ready_a combinational on ready_b, valid_b timing and hold, running sum on data_out) is strict.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg        rst_n, valid_a, ready_b;
    reg  [7:0] data_in;
    wire       ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [9:0] data_out_r, data_out_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(data_out_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(data_out_d));

    reg pre_edge = 1;        // reset asserted, no clock edge seen yet
    reg known    = 0;        // a byte has been received since the last reset

    always @(posedge clk) begin
        if (!rst_n) begin pre_edge = 0; known = 0; end
        else if (valid_a && ready_a_r) known = 1;
    end

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        reg bad;
        begin
            samples = samples + 1;
            bad = 0;
            if (!pre_edge && valid_b_r !== valid_b_d) bad = 1;
            if (!pre_edge && rst_n && ready_a_r !== ready_a_d) bad = 1;
            if (!pre_edge && known && data_out_r !== data_out_d) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 5)
                    $display("MISMATCH t=%0t tag=%0d in(v=%b d=%0d rb=%b rst=%b) ref(ra=%b vb=%b do=%0d) dut(ra=%b vb=%b do=%0d)", $time, tag,
                             valid_a, data_in, ready_b, rst_n, ready_a_r, valid_b_r, data_out_r, ready_a_d, valid_b_d, data_out_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    // stimulus statistics state
    integer vburst = 0, rburst = 0; reg vb_val = 0, rb_val = 1;
    integer dcount = 0;
    integer rst_left = 0;

    function automatic reg pick_bit(input integer mode, input integer which);
        reg r;
        begin
            case (mode)
                0: r = 1'b1;
                1: r = $urandom % 2;
                2: r = ($urandom % 8) == 0;
                3: r = 1'b0;     // placeholder (bursty handled by caller)
                4: r = ($urandom % 8) != 0;
                5: r = 1'b0;
                default: r = $urandom % 2;
            endcase
            pick_bit = r;
        end
    endfunction

    // vmode: 0 always valid, 1 50%, 2 sparse 1/8, 3 bursty, 4 mostly 7/8
    // rmode: 0 always ready, 1 50%, 2 mostly stalled 1/8, 3 long stalls (bursty), 4 mostly ready 7/8, 5 never ready
    // dmode: 0 random, 1 all 255, 2 all 0, 3 extremes, 4 counter
    task automatic run(input integer n, input integer vmode, input integer rmode, input integer dmode, input integer prst);
        integer i, k;
        reg v, rb;
        reg [7:0] d;
        begin
            for (i = 0; i < n; i = i + 1) begin
                @(posedge clk); #1;
                // synchronous resets: held 1..3 edges
                if (rst_left > 0) begin
                    rst_left = rst_left - 1;
                    if (rst_left == 0) rst_n = 1;
                end else if (prst > 0 && ($urandom % prst) == 0) begin
                    rst_n = 0; pre_edge = 1; known = 0; rst_left = 1 + ($urandom % 3);
                end
                // valid_a
                if (vmode == 3) begin
                    if (vburst == 0) begin vb_val = ~vb_val; vburst = 1 + ($urandom % (vb_val ? 24 : 40)); end
                    vburst = vburst - 1; v = vb_val;
                end else v = pick_bit(vmode, 0);
                // ready_b
                if (rmode == 3) begin
                    if (rburst == 0) begin rb_val = ~rb_val; rburst = 1 + ($urandom % (rb_val ? 6 : 45)); end
                    rburst = rburst - 1; rb = rb_val;
                end else rb = pick_bit(rmode, 1);
                // data
                case (dmode)
                    0: d = $urandom;
                    1: d = 8'hFF;
                    2: d = 8'h00;
                    3: begin k = $urandom % 6; d = (k == 0) ? 8'h00 : (k == 1) ? 8'hFF : (k == 2) ? 8'h01 : (k == 3) ? 8'hFE : (k == 4) ? 8'h80 : 8'h7F; end
                    default: begin d = dcount[7:0]; dcount = dcount + 37; end
                endcase
                valid_a = v; ready_b = rb; data_in = d;
                if (($urandom % 4) == 0) begin        // re-drive mid-cycle: the values present at the edge count
                    #5;
                    if ($urandom % 2) ready_b = pick_bit(rmode == 5 ? 5 : 1, 1);
                    if ($urandom % 2) valid_a = pick_bit(vmode == 0 ? 0 : 1, 0);
                    if ($urandom % 2) data_in = $urandom;
                end
            end
        end
    endtask

    integer s, vm, rm, dm, pr, len;
    initial begin
        rst_n = 0; valid_a = 1; ready_b = 1; data_in = 8'hA5;     // valid data during reset is ignored
        cyc(3); #1 rst_n = 1;
        // directed: continuous input, always ready: first byte right after release
        run(40, 0, 0, 0, 0);
        run(40, 0, 0, 1, 0);          // all 255: 4*255 = 1020 needs the full 10 bits
        run(40, 0, 0, 2, 0);
        // every (vmode, rmode, dmode) combination
        for (vm = 0; vm < 5; vm = vm + 1)
            for (rm = 0; rm < 6; rm = rm + 1)
                for (dm = 0; dm < 5; dm = dm + 1)
                    if (dm == 0 || dm == 1 || (vm + rm + dm) % 3 == 0)
                        run(200 + 10 * dm, vm, rm, dm, 0);
        // same with resets
        for (vm = 0; vm < 5; vm = vm + 1)
            for (rm = 0; rm < 6; rm = rm + 1) begin
                run(400, vm, rm, 0, 25);
                run(300, vm, rm, 1, 40);
            end
        // random segments
        for (s = 0; s < 250; s = s + 1) begin
            vm = $urandom % 5; rm = $urandom % 6; dm = $urandom % 5;
            if (rm == 5 && ($urandom % 2)) rm = 0;
            pr = (($urandom % 3) == 0) ? 0 : (10 + ($urandom % 100));
            len = 50 + ($urandom % 300);
            run(len, vm, rm, dm, pr);
        end
        run(15000, 0, 0, 0, 0);       // full-speed streaming, both sides always ready (no bubbles)
        run(6000, 0, 4, 0, 0);
        run(6000, 4, 3, 3, 0);
        run(6000, 0, 3, 1, 0);
        run(5000, 3, 3, 0, 90);
        valid_a = 0; ready_b = 1; cyc(6);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #200000000; $display("TIMEOUT"); $finish; end
endmodule
