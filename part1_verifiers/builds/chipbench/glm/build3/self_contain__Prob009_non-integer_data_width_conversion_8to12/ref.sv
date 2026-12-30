module RefModule (
    input wire clk,
    input logic rst_n,
    input logic valid_in,
    input logic [7:0] data_in,
    output logic valid_out,
    output logic [11:0] data_out
);
    logic [1:0] count;
    logic [7:0] first, second;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0;
            first <= 0;
            second <= 0;
            valid_out <= 0;
            data_out <= 0;
        end else begin
            valid_out <= 0;
            if (valid_in) begin
                case (count)
                    0: begin first <= data_in; count <= 1; end
                    1: begin second <= data_in; valid_out <= 1; data_out <= {first, data_in[7:4]}; count <= 2; end
                    2: begin valid_out <= 1; data_out <= {second[3:0], data_in}; count <= 0; end
                endcase
            end
        end
    end
endmodule

