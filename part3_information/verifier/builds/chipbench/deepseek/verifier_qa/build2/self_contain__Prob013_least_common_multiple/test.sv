`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, vld_in;
    logic [7:0] A, B;
    logic vld_r, vld_d;
    logic [15:0] lcm_r, lcm_d;
    logic [7:0] mcd_r, mcd_d;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vld_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vld_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(vld_r === (vld_r ^ vld_d ^ vld_r))) errors = errors + 1;
        if (vld_r === 1'b1) begin
            if (!(lcm_r === (lcm_r ^ lcm_d ^ lcm_r))) errors = errors + 1;
            if (!(mcd_r === (mcd_r ^ mcd_d ^ mcd_r))) errors = errors + 1;
        end
    end

    integer timeout;
    task automatic issue_and_wait(input [7:0] av, input [7:0] bv, input integer maxcyc);
        begin
            @(posedge clk);
            A <= av; B <= bv; vld_in <= 1'b1;
            @(posedge clk);
            vld_in <= 1'b0;
            timeout = 0;
            @(negedge clk);
            while ((vld_r !== 1'b1) && (timeout < maxcyc)) begin
                @(negedge clk);
                timeout = timeout + 1;
            end
            @(negedge clk);
        end
    endtask

    integer i;
    initial begin
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        issue_and_wait(6, 4, 40);
        issue_and_wait(12, 18, 40);
        issue_and_wait(7, 7, 40);
        issue_and_wait(20, 12, 40);
        // long 255/1 computation, with several requests arriving while busy
        @(posedge clk); A <= 8'd255; B <= 8'd1; vld_in <= 1'b1;
        @(posedge clk); vld_in <= 1'b0;
        for (i = 0; i < 12; i = i + 1) begin
            @(posedge clk); A <= i[7:0]; B <= 8'd0; vld_in <= 1'b1;
        end
        @(posedge clk); vld_in <= 1'b0;
        timeout = 0;
        @(negedge clk);
        while ((vld_r !== 1'b1) && (timeout < 400)) begin
            @(negedge clk);
            timeout = timeout + 1;
        end
        @(negedge clk);
        for (i = 0; i < 25; i = i + 1)
            issue_and_wait($urandom_range(1,20), $urandom_range(1,20), 100);
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        issue_and_wait(9, 15, 40);
        issue_and_wait(1, 1, 40);
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
