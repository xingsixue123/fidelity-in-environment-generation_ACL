`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic [7:0] a,
    output logic [7:0] b,
    output logic [7:0] c
);
    logic [7:0] xa, xb, xc;

    task automatic rnd_abc();
        case ($urandom_range(0, 7))
            0: begin xa = $urandom; xb = xa; xc = xa; end                            // all equal
            1: begin xa = $urandom; xb = xa; xc = $urandom; end                     // two equal
            2: begin xa = $urandom; xb = $urandom; xc = xb; end
            3: begin xa = $urandom_range(0, 3); xb = $urandom_range(252, 255); xc = $urandom; end
            4: begin xa = 8'hFF; xb = 8'hFF; xc = $urandom_range(250, 255); end
            default: begin xa = $urandom; xb = $urandom; xc = $urandom; end
        endcase
        case ($urandom_range(0, 5))                                             // permute
            0: {xa, xb, xc} = {xa, xb, xc};
            1: {xa, xb, xc} = {xa, xc, xb};
            2: {xa, xb, xc} = {xb, xa, xc};
            3: {xa, xb, xc} = {xb, xc, xa};
            4: {xa, xb, xc} = {xc, xa, xb};
            default: {xa, xb, xc} = {xc, xb, xa};
        endcase
    endtask

    initial begin
        rst_n <= 1'b0; a <= 8'd10; b <= 8'd20; c <= 8'd30;
        @(posedge clk);
        @(posedge clk);
        rst_n <= 1'b1;
        // directed: minimum in each position, equal values, extremes
        @(posedge clk) {a, b, c} <= {8'd5, 8'd9, 8'd7};
        @(posedge clk) {a, b, c} <= {8'd9, 8'd5, 8'd7};
        @(posedge clk) {a, b, c} <= {8'd9, 8'd7, 8'd5};
        @(posedge clk) {a, b, c} <= {8'd0, 8'd0, 8'd0};
        @(posedge clk) {a, b, c} <= {8'hFF, 8'hFF, 8'hFF};
        @(posedge clk) {a, b, c} <= {8'h80, 8'h7F, 8'hFF};     // unsigned compare
        @(posedge clk) {a, b, c} <= {8'hFF, 8'h80, 8'h7F};
        @(posedge clk) {a, b, c} <= {8'h01, 8'hFE, 8'h01};
        @(posedge clk) {a, b, c} <= {8'hFE, 8'h01, 8'h00};
        @(posedge clk) {a, b, c} <= {8'h40, 8'h40, 8'h3F};
        @(posedge clk) {a, b, c} <= {8'h3F, 8'h40, 8'h40};
        @(posedge clk) {a, b, c} <= {8'hC8, 8'h64, 8'h96};
        repeat (3) @(posedge clk);                              // hold constant
        // random, inputs change at rising edges
        repeat (400) begin
            @(posedge clk);
            rnd_abc();
            {a, b, c} <= {xa, xb, xc};
        end
        // synchronous-looking reset (asserted / released at rising edges) in a busy pipeline
        @(posedge clk) {a, b, c} <= {8'd50, 8'd60, 8'd70};
        @(posedge clk) {a, b, c} <= {8'd80, 8'd90, 8'd100};
        @(posedge clk) rst_n <= 1'b0; {a, b, c} <= {8'd33, 8'd44, 8'd55};
        @(posedge clk) rst_n <= 1'b1; {a, b, c} <= {8'd66, 8'd77, 8'd88};
        @(posedge clk) {a, b, c} <= {8'd99, 8'd111, 8'd122};
        repeat (4) @(posedge clk);
        // asynchronous reset asserted and released between clock edges
        @(posedge clk) {a, b, c} <= {8'd200, 8'd150, 8'd175};
        @(posedge clk) {a, b, c} <= {8'd120, 8'd140, 8'd130};
        @(negedge clk) #2 rst_n <= 1'b0;
        @(negedge clk) #1 rst_n <= 1'b1;
        @(posedge clk) {a, b, c} <= {8'd17, 8'd18, 8'd19};
        repeat (4) @(posedge clk);
        @(posedge clk) {a, b, c} <= {8'd210, 8'd211, 8'd212};
        @(posedge clk) {a, b, c} <= {8'd213, 8'd214, 8'd215};
        #3 rst_n <= 1'b0;                                       // short pulse inside one cycle
        #2 rst_n <= 1'b1;
        repeat (4) @(posedge clk);
        // random, inputs change at falling edges
        repeat (400) begin
            @(negedge clk);
            rnd_abc();
            {a, b, c} <= {xa, xb, xc};
            if ($urandom_range(0, 59) == 0) begin
                #($urandom_range(1, 4)) rst_n <= 1'b0;
                #($urandom_range(2, 12)) rst_n <= 1'b1;
            end
        end
        // random, inputs change at both edges, occasional resets
        repeat (400) begin
            @(clk);
            rnd_abc();
            {a, b, c} <= {xa, xb, xc};
            if ($urandom_range(0, 79) == 0) rst_n <= 1'b0;
            else rst_n <= 1'b1;
        end
        @(posedge clk) rst_n <= 1'b1;
        repeat (3) @(posedge clk);
        #1 $finish;
    end
endmodule

// Environment-provided submodule: the graded designs show that the official environment
// supplies a module 'slave_mod' (2-input unsigned minimum, registered, async active-low reset)
// that candidates may instantiate without defining it.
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

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_d;
        int errortime_d;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [7:0] a, b, c;
    logic [7:0] d_ref, d_dut;

    stimulus_gen stim1 (.clk, .rst_n, .a, .b, .c);
    RefModule good1 (.clk, .rst_n, .a, .b, .c, .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    wire tb_match = ( { d_ref } === ( { d_ref } ^ { d_dut } ^ { d_ref } ) );

    // Sample 1 time unit before every clock edge (both phases).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin
            if (stats1.errors_d == 0) stats1.errortime_d = $time;
            stats1.errors_d++;
        end
        #1;
    end

    final begin
        if (stats1.errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", stats1.errors_d, stats1.errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
