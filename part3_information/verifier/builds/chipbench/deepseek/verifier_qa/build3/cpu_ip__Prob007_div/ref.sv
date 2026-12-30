`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst,
    input signed_div_i,
    input [31:0] opdata1_i,
    input [31:0] opdata2_i,
    input start_i,
    input annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
    localparam IDLE = 2'd0;
    localparam BUSY = 2'd1;
    localparam DONE = 2'd2;

    reg [1:0] state;
    reg [5:0] cnt;
    reg zero_div;
    reg [31:0] mag_a, mag_b;

    function [31:0] magnitude(input [31:0] x, input is_signed);
        begin
            if (is_signed && x[31])
                magnitude = (~x) + 32'd1;
            else
                magnitude = x;
        end
    endfunction

    function [63:0] make_result(input [31:0] a, input [31:0] b,
                                input is_signed, input [31:0] cur_a, input [31:0] cur_b);
        reg [31:0] q, r;
        begin
            q = a / b;
            r = a % b;
            if (is_signed) begin
                if (cur_a[31] ^ cur_b[31]) q = (~q) + 32'd1;
                if (cur_a[31]) r = (~r) + 32'd1;
            end
            make_result = {r, q};
        end
    endfunction

    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            cnt <= 6'd0;
            zero_div <= 1'b0;
            mag_a <= 32'd0;
            mag_b <= 32'd0;
            result_o <= 64'd0;
            ready_o <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    ready_o <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i) begin
                        mag_a <= magnitude(opdata1_i, signed_div_i);
                        mag_b <= magnitude(opdata2_i, signed_div_i);
                        zero_div <= (opdata2_i == 32'd0);
                        cnt <= 6'd0;
                        state <= BUSY;
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        state <= IDLE;
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                    end else if (zero_div) begin
                        if (cnt == 6'd0) begin
                            cnt <= 6'd1;
                        end else begin
                            if (start_i) begin
                                ready_o <= 1'b1;
                                result_o <= 64'd0;
                                state <= DONE;
                            end else begin
                                ready_o <= 1'b0;
                                result_o <= 64'd0;
                                state <= IDLE;
                            end
                        end
                    end else begin
                        if (cnt == 6'd33) begin
                            if (start_i) begin
                                ready_o <= 1'b1;
                                result_o <= make_result(mag_a, mag_b, signed_div_i, opdata1_i, opdata2_i);
                                state <= DONE;
                            end else begin
                                ready_o <= 1'b0;
                                result_o <= 64'd0;
                                state <= IDLE;
                            end
                        end else begin
                            cnt <= cnt + 6'd1;
                        end
                    end
                end
                DONE: begin
                    if (start_i) begin
                        ready_o <= 1'b1;
                    end else begin
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                        state <= IDLE;
                    end
                end
                default: begin
                    state <= IDLE;
                    ready_o <= 1'b0;
                    result_o <= 64'd0;
                end
            endcase
        end
    end
endmodule
