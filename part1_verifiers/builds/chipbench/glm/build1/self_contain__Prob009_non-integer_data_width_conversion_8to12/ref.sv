module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic valid_in,
    input  logic [7:0] data_in,
    output logic valid_out,
    output logic [11:0] data_out
);
    int count;
    logic [7:0] b0, b1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin valid_out <= 0; data_out <= 0; count <= 0; b0 <= 0; b1 <= 0; end
        else begin
            valid_out <= 0;
            if (valid_in) begin
                case (count)
                    0: begin b0 <= data_in; count <= 1; end
                    1: begin b1 <= data_in; valid_out <= 1; data_out <= {b0, data_in[7:4]}; count <= 2; end
                    2: begin valid_out <= 1; data_out <= {b1[3:0], data_in}; count <= 0; end
                endcase
            end
        end
    end
endmodule
