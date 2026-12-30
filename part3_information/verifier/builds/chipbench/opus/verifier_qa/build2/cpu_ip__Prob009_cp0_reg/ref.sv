`default_nettype wire
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    // exception decode
    reg        exc_take;
    reg        exc_always_epc;
    reg [4:0]  exc_code;
    always @(*) begin
        exc_take = 1'b1; exc_always_epc = 1'b0; exc_code = 5'd0;
        case (excepttype_i)
            32'h00000001: begin exc_code = 5'd0; exc_always_epc = 1'b1; end
            32'h00000008: exc_code = 5'd8;
            32'h0000000a: exc_code = 5'd10;
            32'h0000000d: exc_code = 5'd13;
            32'h0000000c: exc_code = 5'd12;
            default:      exc_take = 1'b0;
        endcase
    end

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'h0;
            compare_o   <= 32'h0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'h0;
            epc_o       <= 32'h0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'h0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o <= data_i;
                    R_CAUSE:   begin
                                   cause_o[9:8] <= data_i[9:8];
                                   cause_o[23]  <= data_i[23];
                                   cause_o[22]  <= data_i[22];
                               end
                    default: ;
                endcase
            end
            if (exc_take) begin
                if (exc_always_epc || status_o[1] == 1'b0) begin
                    if (is_in_delayslot_i) begin
                        epc_o       <= current_inst_addr_i - 32'd4;
                        cause_o[31] <= 1'b1;
                    end else begin
                        epc_o       <= current_inst_addr_i;
                        cause_o[31] <= 1'b0;
                    end
                end
                status_o[1]  <= 1'b1;
                cause_o[6:2] <= exc_code;
            end else if (excepttype_i == 32'h0000000e) begin
                status_o[1] <= 1'b0;   // ERET
            end
        end
    end

    // read port: combinational, 0 during reset, holds for unlisted addresses
    always @(*) begin
        if (rst) data_o = 32'h0;
        else begin
            case (raddr_i)
                R_COUNT:   data_o = count_o;
                R_COMPARE: data_o = compare_o;
                R_STATUS:  data_o = status_o;
                R_CAUSE:   data_o = cause_o;
                R_EPC:     data_o = epc_o;
                R_PRID:    data_o = prid_o;
                R_CONFIG:  data_o = config_o;
                default:   ;   // unlisted address: keep previous value
            endcase
        end
    end
endmodule
