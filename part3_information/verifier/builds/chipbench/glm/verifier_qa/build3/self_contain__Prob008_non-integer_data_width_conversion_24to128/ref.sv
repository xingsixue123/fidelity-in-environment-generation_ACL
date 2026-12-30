module RefModule(input clk, rst_n, valid_in, input logic [23:0] data_in,
    output reg valid_out, output reg [127:0] data_out);
    logic [79:0] buffer;
    logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 0; data_out <= 0; buffer <= 0; count <= 0;
        end else begin
            if (valid_out) valid_out <= 0;
            if (valid_in) begin
                case (count)
                    5: begin data_out <= {buffer,data_in[23:16]}; valid_out <= 1; end
                    10: begin data_out <= {buffer,data_in[23:8]}; valid_out <= 1; end
                    15: begin data_out <= {buffer,data_in}; valid_out <= 1; end
                    default: buffer <= {buffer[55:0],data_in};
                endcase
                count <= (count==15) ? 0 : count+1;
            end
        end
    end
endmodule
