// Reference: 8-bit -> 12-bit width converter. Inputs are processed in groups of three bytes b1,b2,b3:
// 2nd input -> {b1, b2[7:4]} with valid_out for one cycle, 3rd input -> {b2[3:0], b3} with valid_out for one cycle.
// Outputs are registered (appear the cycle after the edge that samples the input); data_out holds between outputs.
// Async active-low reset clears valid_out/data_out and discards the partial group.
module RefModule (
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [7:0]  data_in,
    output reg    valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] b1, b2;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            cnt       <= 2'd0;
            b1        <= 8'd0;
            b2        <= 8'd0;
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
