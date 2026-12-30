module RefModule (
    input wire clk,
    input logic rst_n,
    input logic valid_in,
    input logic [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out
);
    logic [3:0] count;
    logic [127:0] shift;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0;
            shift <= 0;
            valid_out <= 0;
            data_out <= 0;
        end else begin
            valid_out <= 0;
            if (valid_in) begin
                shift <= {shift[103:0], data_in};
                count <= count + 1;
                case (count)
                    4'd5:  begin valid_out <= 1; data_out <= {shift[119:0], data_in[23:16]}; end
                    4'd10: begin valid_out <= 1; data_out <= {shift[103:0], data_in[23:8]}; end
                    4'd15: begin valid_out <= 1; data_out <= {shift[104:0], data_in[23:0]}; end
                endcase
            end
        end
    end
endmodule

