module RefModule(
    input  wire        clk,
    input  wire        rst,
    input  wire        signed_div_i,
    input  wire [31:0] opdata1_i,
    input  wire [31:0] opdata2_i,
    input  wire        start_i,
    input  wire        annul_i,
    output reg  [63:0] result_o,
    output reg         ready_o
);
    localparam [1:0] IDLE=2'd0, BUSY=2'd1, READY=2'd2;
    reg [1:0] state;
    reg [6:0] cycles;
    reg [31:0] a_lat, b_lat;
    reg sign_lat, zero_div;

    function [63:0] make_result(input sign_mode, input [31:0] a, input [31:0] b);
        reg [31:0] q, r;
        begin
            if (b == 32'd0) begin
                q = 32'd0; r = 32'd0;
            end else if (sign_mode) begin
                if (a == 32'h80000000 && b == 32'hffffffff) begin
                    q = 32'h80000000; r = 32'd0;
                end else begin
                    q = $signed(a) / $signed(b);
                    r = $signed(a) % $signed(b);
                end
            end else begin
                q = a / b;
                r = a % b;
            end
            make_result = {r, q};
        end
    endfunction

    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE; cycles <= 7'd0; ready_o <= 1'b0; result_o <= 64'd0;
            a_lat <= 32'd0; b_lat <= 32'd0; sign_lat <= 1'b0; zero_div <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    ready_o <= 1'b0; result_o <= 64'd0;
                    if (start_i) begin
                        a_lat <= opdata1_i;
                        b_lat <= opdata2_i;
                        sign_lat <= signed_div_i;
                        zero_div <= (opdata2_i == 32'd0);
                        cycles <= 7'd0;
                        state <= BUSY;
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        state <= IDLE; ready_o <= 1'b0; result_o <= 64'd0; cycles <= 7'd0;
                    end else if (cycles + 7'd1 >= (zero_div ? 7'd2 : 7'd34)) begin
                        if (start_i) begin
                            result_o <= zero_div ? 64'd0 : make_result(sign_lat, a_lat, b_lat);
                            ready_o <= 1'b1;
                            state <= READY;
                        end else begin
                            state <= IDLE; ready_o <= 1'b0; result_o <= 64'd0;
                        end
                    end else begin
                        cycles <= cycles + 7'd1;
                    end
                end
                READY: begin
                    if (start_i) begin
                        ready_o <= 1'b1;
                    end else begin
                        ready_o <= 1'b0; result_o <= 64'd0; state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
