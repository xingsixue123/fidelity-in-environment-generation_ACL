`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, signed_div_i, start_i, annul_i;
    logic [31:0] opdata1_i, opdata2_i;
    logic [63:0] res_r, res_d;
    logic ready_r, ready_d;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                .result_o(res_r), .ready_o(ready_r));
    TopModule d(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                .result_o(res_d), .ready_o(ready_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(res_r === (res_r ^ res_d ^ res_r))) errors = errors + 1;
        if (!(ready_r === (ready_r ^ ready_d ^ ready_r))) errors = errors + 1;
    end

    integer timeout;
    task automatic do_div(input logic sgn, input [31:0] a, input [31:0] b);
        begin
            @(posedge clk);
            signed_div_i <= sgn; opdata1_i <= a; opdata2_i <= b;
            start_i <= 1'b1; annul_i <= 1'b0;
            timeout = 0;
            @(negedge clk);
            while ((ready_r !== 1'b1) && (timeout < 100)) begin
                @(negedge clk);
                timeout = timeout + 1;
            end
            @(posedge clk);
            start_i <= 1'b0;
            timeout = 0;
            @(negedge clk);
            while ((ready_r !== 1'b0) && (timeout < 20)) begin
                @(negedge clk);
                timeout = timeout + 1;
            end
        end
    endtask

    task automatic drop_start(input logic sgn, input [31:0] a, input [31:0] b);
        begin
            @(posedge clk);
            signed_div_i <= sgn; opdata1_i <= a; opdata2_i <= b;
            start_i <= 1'b1; annul_i <= 1'b0;
            repeat (5) @(posedge clk);
            start_i <= 1'b0;
            repeat (40) @(posedge clk);
        end
    endtask

    task automatic do_div_changing(input logic sgn);
        begin
            @(posedge clk);
            signed_div_i <= sgn;
            opdata1_i <= $urandom;
            opdata2_i <= $urandom;
            start_i <= 1'b1;
            annul_i <= 1'b0;
            timeout = 0;
            @(negedge clk);
            while ((ready_r !== 1'b1) && (timeout < 100)) begin
                @(posedge clk);
                opdata1_i <= $urandom;
                opdata2_i <= $urandom;
                @(negedge clk);
                timeout = timeout + 1;
            end
            @(posedge clk);
            start_i <= 1'b0;
            timeout = 0;
            @(negedge clk);
            while ((ready_r !== 1'b0) && (timeout < 20)) begin
                @(negedge clk);
                timeout = timeout + 1;
            end
        end
    endtask

    integer i;
    initial begin
        rst = 1; signed_div_i = 0; start_i = 0; annul_i = 0; opdata1_i = 0; opdata2_i = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst = 0;
        do_div(0, 32'd100, 32'd7);
        do_div(0, 32'd200, 32'd13);
        do_div(0, 32'hFFFFFFFF, 32'd1);
        do_div(0, 32'd17, 32'd0);
        do_div(1, 32'd100, 32'd7);
        do_div(1, -32'sd100, 32'd7);
        do_div(1, 32'd100, -32'sd7);
        do_div(1, -32'sd100, -32'sd7);
        do_div(1, -32'sd7, 32'd0);
        // annul in the middle of a calculation
        @(posedge clk);
        signed_div_i <= 1'b0; opdata1_i <= 32'd12345; opdata2_i <= 32'd7; start_i <= 1'b1; annul_i <= 1'b0;
        repeat (4) @(posedge clk);
        annul_i <= 1'b1;
        @(posedge clk); annul_i <= 1'b0; start_i <= 1'b0;
        repeat (40) @(posedge clk);
        // start dropping mid-computation: no result must appear
        drop_start(0, 32'd400, 32'd3);
        do_div(0, 32'd400, 32'd3);
        // operands changing throughout the computation
        do_div_changing(0);
        do_div_changing(1);
        do_div_changing(1);
        do_div_changing(0);
        // random section, including operands changing while busy and start dropping
        for (i = 0; i < 30; i = i + 1) begin
            if ((i % 5) == 0)
                drop_start($urandom, $urandom, ($urandom & 1) ? $urandom : 32'd0);
            else if ((i % 7) == 0)
                do_div_changing($urandom);
            else
                do_div($urandom, $urandom, ($urandom & 3) ? $urandom : 32'd0);
        end
        do_div(0, 32'd9, 32'd2);
        do_div(1, 32'd9, 32'd2);
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
