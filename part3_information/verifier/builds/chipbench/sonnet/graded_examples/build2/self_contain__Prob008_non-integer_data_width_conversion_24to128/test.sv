`timescale 1ns/1ps
// Testbench for the 24 -> 128 bit data width converter (valid-only handshakes, async active-low reset, registered outputs).
// Inputs change after a clock edge (+1ns); outputs of RefModule and TopModule are compared with !== 4ns and 9ns after every
// posedge (also during reset) plus extra points around asynchronous reset assertions/releases between clock edges.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg                rst_n, valid_in;
    reg  [24-1:0]    data_in;
    wire               valid_out_r, valid_out_d;
    wire [128-1:0]    data_out_r, data_out_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_r), .data_out(data_out_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_d), .data_out(data_out_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({valid_out_r, data_out_r} !== {valid_out_d, data_out_d}) begin
                errors = errors + 1;
                if (errors <= 5)
                    $display("MISMATCH t=%0t tag=%0d in(v=%b d=%h rst=%b) ref(v=%b d=%h) dut(v=%b d=%h)", $time, tag,
                             valid_in, data_in, rst_n, valid_out_r, data_out_r, valid_out_d, data_out_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    integer burst_left = 0; reg burst_val = 0;
    integer rst_left = 0;
    integer dcount = 0;

    // vmode: 0 always valid, 1 50%, 2 sparse 1/8, 3 bursty with long gaps, 4 mostly valid 7/8
    // dmode: 0 random, 1 all ones, 2 all zeros, 3 extremes mix, 4 counter pattern
    // prst : 1/prst chance per cycle of an asynchronous reset (0 = never); reset is asserted between clock edges,
    //        either as a 1ns pulse that touches no clock edge or held across 1..3 edges, released between edges
    task automatic run(input integer n, input integer vmode, input integer dmode, input integer prst);
        integer i, k, nh;
        reg v;
        reg [24-1:0] d;
        reg act;
        begin
            for (i = 0; i < n; i = i + 1) begin
                @(posedge clk); #1;
                case (vmode)
                    0: v = 1'b1;
                    1: v = $urandom % 2;
                    2: v = ($urandom % 8) == 0;
                    3: begin
                        if (burst_left == 0) begin burst_val = ~burst_val; burst_left = 1 + ($urandom % (burst_val ? 20 : 40)); end
                        burst_left = burst_left - 1; v = burst_val;
                    end
                    default: v = ($urandom % 8) != 0;
                endcase
                case (dmode)
                    0: d = {$urandom, $urandom};
                    1: d = {24{1'b1}};
                    2: d = {24{1'b0}};
                    3: begin k = $urandom % 5; d = (k == 0) ? {24{1'b0}} : (k == 1) ? {24{1'b1}} : (k == 2) ? {{24-1{1'b0}},1'b1} : (k == 3) ? {1'b1,{24-1{1'b0}}} : {$urandom, $urandom}; end
                    default: begin d = dcount; dcount = dcount + 1; end
                endcase
                valid_in = v; data_in = d;
                act = 0;
                if (rst_left > 0) begin
                    act = 1;
                    rst_left = rst_left - 1;
                    if (rst_left == 0) begin #(1 + ($urandom % 6)); rst_n = 1; #0.5 check(7); end
                end else if (prst > 0 && ($urandom % prst) == 0) begin
                    act = 1;
                    #($urandom % 5);
                    rst_n = 0; #0.5 check(5); #0.5 check(6);
                    nh = $urandom % 4;
                    if (nh == 0) begin rst_n = 1; #0.5 check(7); end
                    else rst_left = nh;
                end
                if (!act && ($urandom % 4) == 0) begin      // re-drive mid-cycle: the values present at the edge count
                    #5;
                    if ($urandom % 2) valid_in = $urandom % 2;
                    if ($urandom % 2) data_in = {$urandom, $urandom};
                end
            end
            // make sure an unfinished reset does not leak into the next run
            if (rst_left > 0) begin
                @(posedge clk); #1; rst_n = 1; rst_left = 0;
            end
        end
    endtask

    integer s, vm, dm, pr, len, k, m;
    initial begin
        rst_n = 0; valid_in = 1; data_in = {24{1'b1}};          // valid input during reset is ignored
        cyc(3); #1 rst_n = 1;
        dcount = 1;
        run(120, 0, 4, 0);                      // first inputs right after reset release, counter data
        run(120, 3, 0, 0);
        // reset at each position within the group, then a full group right after
        for (k = 0; k < 16; k = k + 1) begin
            for (m = 0; m < k; m = m + 1) begin @(posedge clk); #1 valid_in = 1; data_in = {$urandom, $urandom}; end
            @(posedge clk); #1 valid_in = 1; data_in = {$urandom, $urandom};
            #(2 + k % 4); rst_n = 0; #0.5 check(8); #0.5 check(9);
            if (k % 2) begin cyc(1); #(1 + k % 5); end       // held across one edge, released at +1..+5
            rst_n = 1; #0.5 check(10);                        // else: 1ns pulse touching no clock edge
            for (m = 0; m < 2 * 16 + 3; m = m + 1) begin @(posedge clk); #1 valid_in = 1; data_in = {$urandom, $urandom}; end
            valid_in = 0; cyc(3);
        end
        // reset held while valid inputs keep coming (all ignored), released with valid_in high
        for (k = 0; k < 4; k = k + 1) begin
            @(posedge clk); #1 rst_n = 0; valid_in = 1; data_in = {24{1'b1}}; #1 check(11);
            cyc(1 + k); #1 valid_in = 1; data_in = $urandom; #2 rst_n = 1; #0.5 check(12);
            for (m = 0; m < 3 * 16 + 1; m = m + 1) begin @(posedge clk); #1 valid_in = 1; data_in = {$urandom, $urandom}; end
        end
        // all valid / mode / data combinations without reset
        for (vm = 0; vm < 5; vm = vm + 1)
            for (dm = 0; dm < 5; dm = dm + 1)
                run(220, vm, dm, 0);
        // same with async resets of different densities
        for (vm = 0; vm < 5; vm = vm + 1)
            for (dm = 0; dm < 5; dm = dm + 1) begin
                run(220, vm, dm, 40);
                run(220, vm, dm, 9);
            end
        // random segments
        for (s = 0; s < 200; s = s + 1) begin
            vm = $urandom % 5; dm = $urandom % 5;
            pr = (($urandom % 3) == 0) ? 0 : (6 + ($urandom % 150));
            len = 40 + ($urandom % 300);
            run(len, vm, dm, pr);
        end
        // long runs: many wraps of the group counter
        run(6000, 0, 0, 0);
        run(6000, 1, 0, 0);
        run(6000, 3, 0, 0);
        run(6000, 4, 3, 0);
        run(6000, 1, 0, 97);
        run(6000, 0, 0, 29);
        valid_in = 0; cyc(4);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #200000000; $display("TIMEOUT"); $finish; end
endmodule
