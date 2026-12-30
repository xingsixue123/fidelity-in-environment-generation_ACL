// Reference 8-bit -> 12-bit converter: three 8-bit inputs (A,B,C) produce two 12-bit words: {A, B[7:4]} on the 2nd input
// and {B[3:0], C} on the 3rd. Outputs are registered (valid_out one cycle, data_out holds). Async active-low reset.
module RefModule (
    input        clk,
    input        rst_n,
    input        valid_in,
    input  [7:0] data_in,
    output reg   valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] first_b;
    reg [3:0] low_nib;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            first_b   <= 8'd0;
            low_nib   <= 4'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin
                        first_b <= data_in;
                        cnt     <= 2'd1;
                    end
                    2'd1: begin
                        data_out  <= {first_b, data_in[7:4]};
                        low_nib   <= data_in[3:0];
                        valid_out <= 1'b1;
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {low_nib, data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
