module RefModule (
    input        clk,
    input        rst_n,
    input        valid_in,
    input  [7:0] data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    // Groups of three 8-bit inputs (A,B,C) give two 12-bit outputs:
    //   on B: {A, B[7:4]}   on C: {B[3:0], C}
    // Registered outputs: valid_out is high for one cycle after the edge that samples B / C; data_out holds in between.
    reg [1:0] cnt;
    reg [7:0] b1, b2;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            b1        <= 8'd0;
            b2        <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin b1 <= data_in; cnt <= 2'd1; end
                    2'd1: begin
                        b2        <= data_in;
                        data_out  <= {b1, data_in[7:4]};
                        valid_out <= 1'b1;
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {b2[3:0], data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
