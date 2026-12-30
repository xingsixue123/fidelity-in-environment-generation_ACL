module RefModule(
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    reg [7:0] first_byte, second_byte;
    reg [1:0] count;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0; data_out <= 12'd0; first_byte <= 8'd0; second_byte <= 8'd0; count <= 2'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (count)
                    2'd0: begin first_byte <= data_in; count <= 2'd1; end
                    2'd1: begin
                        data_out <= {first_byte, data_in[7:4]};
                        valid_out <= 1'b1;
                        second_byte <= data_in;
                        count <= 2'd2;
                    end
                    default: begin
                        data_out <= {second_byte[3:0], data_in};
                        valid_out <= 1'b1;
                        count <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
