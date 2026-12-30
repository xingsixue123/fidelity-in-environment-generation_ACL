// Reference model: 8-bit -> 12-bit data width conversion.
// Groups of three input bytes b1,b2,b3 produce two 12-bit outputs:
//   on b2: {b1, b2[7:4]}      on b3: {b2[3:0], b3}
module RefModule (
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;      // position inside the group of three (0,1,2)
    reg [7:0] b1;       // first byte of the group
    reg [3:0] lo2;      // low nibble of the second byte

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            cnt       <= 2'd0;
            b1        <= 8'd0;
            lo2       <= 4'd0;
        end else begin
            valid_out <= 1'b0;                        // one-cycle pulse, registered
            if (valid_in) begin
                case (cnt)
                    2'd0: begin
                        b1  <= data_in;
                        cnt <= 2'd1;
                    end
                    2'd1: begin
                        data_out  <= {b1, data_in[7:4]};
                        valid_out <= 1'b1;
                        lo2       <= data_in[3:0];
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {lo2, data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
