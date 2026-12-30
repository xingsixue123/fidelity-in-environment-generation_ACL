module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    // Groups of three bytes b1 b2 b3 -> {b1, b2[7:4]} on the 2nd input, {b2[3:0], b3} on the 3rd input.
    reg [1:0] cnt;      // inputs of the current group already received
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
                    2'd0: begin
                        b1  <= data_in;
                        cnt <= 2'd1;
                    end
                    2'd1: begin
                        b2        <= data_in;
                        cnt       <= 2'd2;
                        valid_out <= 1'b1;
                        data_out  <= {b1, data_in[7:4]};
                    end
                    default: begin
                        cnt       <= 2'd0;
                        valid_out <= 1'b1;
                        data_out  <= {b2[3:0], data_in};
                    end
                endcase
            end
        end
    end
endmodule
