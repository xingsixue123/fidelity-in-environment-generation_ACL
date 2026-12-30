`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, pass_request;
    logic [7:0] clock_r, clock_d;
    logic red_r, yellow_r, green_r, red_d, yellow_d, green_d;
    integer errors = 0, samples = 0;

    wire [10:0] refv = {clock_r, red_r, yellow_r, green_r};
    wire [10:0] dutv = {clock_d, red_d, yellow_d, green_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                .clock(clock_r), .red(red_r), .yellow(yellow_r), .green(green_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                .clock(clock_d), .red(red_d), .yellow(yellow_d), .green(green_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; pass_request = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (150) begin
            @(posedge clk);
            pass_request <= (($urandom & 31) == 0);
        end
        // hold a request during green
        repeat (80) begin
            @(posedge clk);
            pass_request <= 1'b1;
        end
        repeat (400) begin
            @(posedge clk);
            pass_request <= (($urandom & 15) == 0);
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (250) begin
            @(posedge clk);
            pass_request <= (($urandom & 7) == 0);
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
