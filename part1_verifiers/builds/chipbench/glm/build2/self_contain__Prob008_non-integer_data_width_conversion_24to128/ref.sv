module RefModule(
    input clk, rst_n, valid_in, input [23:0] data_in,
    output logic valid_out, output logic [127:0] data_out
);
    logic [6:0] pending; logic [151:0] work, shifted; logic [127:0] acc;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin pending<=0; work<=0; shifted<=0; valid_out<=0; data_out<=0; end
        else begin
            valid_out <= 0;
            if (valid_in) begin
                work = {acc[127:0], data_in};
                if (pending + 24 >= 128) begin
                    shifted = work << (152 - (pending + 24));
                    data_out <= shifted[151:24];
                    acc <= shifted[127:0];
                    pending <= pending + 24 - 128;
                    valid_out <= 1;
                end else begin
                    acc <= work[127:0];
                    pending <= pending + 24;
                end
            end
        end
    end
endmodule
