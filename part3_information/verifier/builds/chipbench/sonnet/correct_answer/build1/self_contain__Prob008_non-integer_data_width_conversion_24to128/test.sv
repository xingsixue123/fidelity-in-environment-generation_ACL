`timescale 1ns/1ps
// Testbench: 24-bit -> 128-bit width converter. Cycle-exact comparison against RefModule.
// Per clock cycle (posedge at t0): sample at t0+1 (after NBA), inputs/rst change at t0+3,
// sample t0+4, async-reset change at t0+6, sample t0+7, sample t0+9 (just before next edge).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg          rst_n;
    reg          valid_in;
    reg  [23:0]  data_in;
    wire         r_valid_out, d_valid_out;
    wire [127:0] r_data_out,  d_data_out;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(r_valid_out), .data_out(r_data_out));
    TopModule dut   (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(d_valid_out), .data_out(d_data_out));

    integer seed    = 32'h2f6c91a7;
    integer errors  = 0;
    integer nsamp   = 0;
    reg     chk     = 1'b0;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    task sample;
        begin
            if (chk) begin
                nsamp = nsamp + 1;
                if (r_valid_out !== d_valid_out || r_data_out !== d_data_out) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d ref v=%b d=%h | dut v=%b d=%h", $time,
                                 r_valid_out, r_data_out, d_valid_out, d_data_out);
                end
            end
        end
    endtask

    // one clock cycle: rst_n=ra from t0+3, rst_n=rb from t0+6; valid_in/data_in set at t0+3
    task step(input ra, input rb, input v, input [23:0] d);
        begin
            @(posedge clk);
            #1 sample;
            #2 begin rst_n = ra; valid_in = v; data_in = d; end
            #1 sample;
            #2 rst_n = rb;
            #1 sample;
            #2 sample;
        end
    endtask

    task nstep(input v, input [23:0] d);
        step(1'b1, 1'b1, v, d);
    endtask

    // random-valid cycle with random data (also random garbage when valid is low)
    task rstep(input ra, input rb, input integer pv);
        reg [23:0] d;
        reg        v;
        begin
            d = $random(seed);
            v = (rn(100) < pv);
            step(ra, rb, v, d);
        end
    endtask

    task rand_cycles(input integer n, input integer pv, input integer prst);
        integer i, m, h;
        begin
            for (i = 0; i < n; i = i + 1) begin
                if (rn(1000) < prst) begin
                    m = rn(3);
                    h = rn(3);
                    case (m)
                        0: begin rstep(1'b0, 1'b0, pv); repeat (h) rstep(1'b0, 1'b0, pv); end // held
                        1: rstep(1'b0, 1'b1, pv);                                          // pulse between edges
                        default: begin rstep(1'b1, 1'b0, pv); repeat (h) rstep(1'b0, 1'b0, pv); end // late assert
                    endcase
                end else
                    rstep(1'b1, 1'b1, pv);
            end
        end
    endtask

    task feed(input integer cnt);      // back-to-back valid inputs
        integer i;
        begin
            for (i = 0; i < cnt; i = i + 1) begin
                step(1'b1, 1'b1, 1'b1, $random(seed));
            end
        end
    endtask

    task idle(input integer cnt);
        integer i;
        begin
            for (i = 0; i < cnt; i = i + 1) rstep(1'b1, 1'b1, 0);
        end
    endtask

    integer k, rt, gp, j;

    initial begin
        rst_n = 1'b1; valid_in = 1'b0; data_in = 24'd0;
        #2 rst_n = 1'b0;
        #1 chk = 1'b1;
        // reset held with valid inputs presented (must be ignored)
        repeat (4) step(1'b0, 1'b0, 1'b1, $random(seed));
        // directed: three full groups back to back with fixed patterns
        for (j = 0; j < 48; j = j + 1) nstep(1'b1, {j[7:0], ~j[7:0], j[7:0] ^ 8'h5a});
        idle(3);
        for (j = 0; j < 32; j = j + 1) nstep(1'b1, 24'hffffff);
        for (j = 0; j < 32; j = j + 1) nstep(1'b1, 24'h000000);
        for (j = 0; j < 32; j = j + 1) nstep(1'b1, (j[0]) ? 24'hffffff : 24'h000000);
        idle(2);
        // inputs separated by gaps (valid low, garbage data)
        for (j = 0; j < 40; j = j + 1) begin
            nstep(1'b1, $random(seed));
            idle(1 + (j % 3));
        end
        idle(3);
        // reset in the middle of a group, various positions / styles; verify count restarts
        for (k = 1; k <= 17; k = k + 1)
            for (rt = 0; rt < 3; rt = rt + 1)
                for (gp = 0; gp < 3; gp = gp + 1) begin
                    feed(k);
                    if (gp == 1) rstep(1'b1, 1'b1, 0);
                    if (gp == 2) begin rstep(1'b1, 1'b1, 0); rstep(1'b1, 1'b1, 0); end
                    case (rt)
                        0: begin rstep(1'b0, 1'b0, 100); rstep(1'b0, 1'b0, 100); end
                        1: rstep(1'b0, 1'b1, 100);
                        default: begin rstep(1'b1, 1'b0, 100); rstep(1'b0, 1'b0, 100); end
                    endcase
                    feed(20);
                    idle(2);
                end
        // random phases
        rand_cycles(12000, 90, 0);
        rand_cycles(12000, 60, 8);
        rand_cycles(6000, 97, 3);
        rand_cycles(4000, 25, 15);
        idle(4);
        #1 $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
