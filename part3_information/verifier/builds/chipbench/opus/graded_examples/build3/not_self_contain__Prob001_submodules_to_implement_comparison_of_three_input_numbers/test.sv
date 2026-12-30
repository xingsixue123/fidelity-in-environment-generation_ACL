`timescale 1 ps/1 ps
`default_nettype wire

// Environment-provided submodule. The official environment makes a module named
// slave_mod available (registered minimum of two 8-bit unsigned numbers with an
// active-low asynchronous reset); designs may instantiate it without defining it.
module slave_mod (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else        c_out <= (a < b) ? a : b;
    end
endmodule

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic [7:0] a,
    output logic [7:0] b,
    output logic [7:0] c
);
    localparam int NDIR = 34;
    logic [23:0] dir_vec [0:NDIR-1];
    logic [7:0]  x, y, z;
    int          i, rst_hold;

    function automatic logic [7:0] rv();
        logic [7:0] corner [0:7];
        corner[0] = 8'd0;   corner[1] = 8'd1;   corner[2] = 8'd127; corner[3] = 8'd128;
        corner[4] = 8'd129; corner[5] = 8'd254; corner[6] = 8'd255; corner[7] = 8'd64;
        if ($urandom_range(0, 99) < 20) return corner[$urandom_range(0, 7)];
        return 8'($urandom);
    endfunction

    task automatic gen(output logic [7:0] p, output logic [7:0] q, output logic [7:0] r);
        p = rv(); q = rv(); r = rv();
        case ($urandom_range(0, 11))
            0: q = p;
            1: r = p;
            2: r = q;
            3: begin q = p; r = p; end
            4: q = p ^ 8'h80;           // differs only in MSB (signed vs unsigned compare)
            5: r = q ^ 8'h80;
            6: begin q = p + 8'd1; r = p - 8'd1; end
            default: ;
        endcase
    endtask

    initial begin
        // directed vectors {a, b, c}
        dir_vec[0]  = {8'd1,   8'd2,   8'd3};
        dir_vec[1]  = {8'd3,   8'd2,   8'd1};
        dir_vec[2]  = {8'd2,   8'd1,   8'd3};
        dir_vec[3]  = {8'd2,   8'd3,   8'd1};
        dir_vec[4]  = {8'd3,   8'd1,   8'd2};
        dir_vec[5]  = {8'd1,   8'd3,   8'd2};
        dir_vec[6]  = {8'd0,   8'd0,   8'd0};
        dir_vec[7]  = {8'd255, 8'd255, 8'd255};
        dir_vec[8]  = {8'd0,   8'd255, 8'd255};
        dir_vec[9]  = {8'd255, 8'd0,   8'd255};
        dir_vec[10] = {8'd255, 8'd255, 8'd0};
        dir_vec[11] = {8'd128, 8'd127, 8'd200};
        dir_vec[12] = {8'd127, 8'd128, 8'd129};
        dir_vec[13] = {8'd200, 8'd129, 8'd128};
        dir_vec[14] = {8'd255, 8'd128, 8'd127};
        dir_vec[15] = {8'd128, 8'd255, 8'd1};
        dir_vec[16] = {8'd5,   8'd5,   8'd9};
        dir_vec[17] = {8'd9,   8'd5,   8'd5};
        dir_vec[18] = {8'd5,   8'd9,   8'd5};
        dir_vec[19] = {8'd7,   8'd7,   8'd7};
        dir_vec[20] = {8'd254, 8'd255, 8'd253};
        dir_vec[21] = {8'd1,   8'd0,   8'd1};
        dir_vec[22] = {8'd128, 8'd128, 8'd127};
        dir_vec[23] = {8'd100, 8'd50,  8'd25};
        dir_vec[24] = {8'd25,  8'd50,  8'd100};
        dir_vec[25] = {8'd50,  8'd25,  8'd100};
        dir_vec[26] = {8'd240, 8'd15,  8'd60};
        dir_vec[27] = {8'd15,  8'd240, 8'd60};
        dir_vec[28] = {8'd60,  8'd240, 8'd15};
        dir_vec[29] = {8'd170, 8'd85,  8'd170};
        dir_vec[30] = {8'd85,  8'd170, 8'd85};
        dir_vec[31] = {8'd255, 8'd254, 8'd255};
        dir_vec[32] = {8'd16,  8'd8,   8'd4};
        dir_vec[33] = {8'd4,   8'd8,   8'd16};

        // power-up: d undefined until the first reset
        rst_n = 1'b1; a = 8'd17; b = 8'd200; c = 8'd99;
        #2 rst_n = 1'b0;                       // t=2: asynchronous assertion before the first edge
        repeat (3) begin                       // inputs keep changing while in reset
            @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z;
        end
        #3 rst_n = 1'b1;                       // release mid-phase
        for (i = 0; i < NDIR; i++) begin
            @(posedge clk); {a, b, c} <= dir_vec[i];
        end

        // directed: short reset pulse (no clock edge covered) while the pipeline holds data
        @(posedge clk); a <= 8'd200; b <= 8'd201; c <= 8'd202;
        @(posedge clk); a <= 8'd90;  b <= 8'd91;  c <= 8'd92;
        #2 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        repeat (4) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end
        // directed: pulse in the second half of the cycle
        @(posedge clk); a <= 8'd33; b <= 8'd44; c <= 8'd55;
        #7 rst_n = 1'b0;
        #1 rst_n = 1'b1;
        repeat (4) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end
        // directed: reset held across two edges, released just after a rising edge
        @(posedge clk); a <= 8'd10; b <= 8'd20; c <= 8'd30;
        #6 rst_n = 1'b0;
        repeat (2) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end
        @(posedge clk); a <= 8'd77; b <= 8'd66; c <= 8'd88;
        #1 rst_n = 1'b1;
        repeat (6) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end
        // directed: reset released just before a rising edge
        #6 rst_n = 1'b0;
        @(posedge clk); a <= 8'd3; b <= 8'd2; c <= 8'd1;
        #8 rst_n = 1'b1;
        repeat (6) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end

        // random traffic with random asynchronous resets and occasional mid-cycle input changes
        rst_hold = 0;
        for (i = 0; i < 3000; i++) begin
            @(posedge clk);
            gen(x, y, z); a <= x; b <= y; c <= z;
            if (rst_hold > 0) begin
                rst_hold--;
                if (rst_hold == 0) begin
                    case ($urandom_range(0, 3))
                        0: #1 rst_n = 1'b1;
                        1: #3 rst_n = 1'b1;
                        2: #6 rst_n = 1'b1;
                        default: #8 rst_n = 1'b1;
                    endcase
                end
            end else if ($urandom_range(0, 39) == 0) begin
                case ($urandom_range(0, 2))
                    0: begin #1 rst_n = 1'b0; #($urandom_range(1, 2)) rst_n = 1'b1; end
                    1: begin #6 rst_n = 1'b0; #($urandom_range(1, 2)) rst_n = 1'b1; end
                    default: begin
                        if ($urandom_range(0, 1)) #2 rst_n = 1'b0;
                        else                      #7 rst_n = 1'b0;
                        rst_hold = $urandom_range(1, 4);
                    end
                endcase
            end else if ($urandom_range(0, 9) == 0) begin
                #3 gen(x, y, z);               // mid-cycle change: the value at the next edge counts
                a = x; b = y; c = z;
            end
        end
        if (rst_hold > 0) begin @(posedge clk); #2 rst_n = 1'b1; end
        repeat (10) begin @(posedge clk); gen(x, y, z); a <= x; b <= y; c <= z; end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_d = 0, errortime_d = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic       rst_n;
    logic [7:0] a, b, c;
    logic [7:0] d_ref, d_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin
                if (errors_d == 0) errortime_d = $time;
                errors_d++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errors_d, errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
